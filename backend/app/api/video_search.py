"""POST /cases/{id}/search/video|text — Person B search APIs (Phases 3–6)"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator
from app.models.case import Case
from app.core.task_dispatch import run_video_search, run_text_search

router = APIRouter(prefix="/cases/{case_id}/search", tags=["Search"])


class VideoSearchIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=10, ge=1, le=50)
    use_rerank: bool = Field(
        default=True,
        description="Phase 4: CLIP recall → LLaVA re-rank via Ollama",
    )
    clip_recall_k: int = Field(default=50, ge=1, le=100)
    final_top_k: int = Field(default=5, ge=1, le=20)


class VideoSearchHit(BaseModel):
    rank: int
    frame_id: str
    evidence_id: str
    frame_number: int
    timestamp_ms: int
    confidence: float
    claim: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class VideoSearchOut(BaseModel):
    query: str
    total: int
    results: List[VideoSearchHit]
    message: Optional[str] = None
    pipeline: Optional[Dict[str, Any]] = None
    biometric_handoff: Optional[Dict[str, Any]] = None


class TextSearchIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=8, ge=1, le=50)


class TextSearchHit(BaseModel):
    rank: int
    chunk_id: str
    segment_id: Optional[str] = None
    evidence_id: str
    transcript_id: Optional[str] = None
    start_ms: int = 0
    end_ms: int = 0
    speaker_label: Optional[str] = None
    text: str
    confidence: float
    claim: str
    source: Optional[str] = None  # page_index | transcript_chunks
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TextSearchOut(BaseModel):
    query: str
    total: int
    results: List[TextSearchHit]
    message: Optional[str] = None
    pipeline: Optional[Dict[str, Any]] = None


def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == investigator_id,
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.post("/video", response_model=VideoSearchOut)
def search_video(
    case_id: str,
    body: VideoSearchIn,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    query = body.query.strip()

    try:
        payload = run_video_search(
            case_id,
            query,
            top_k=body.top_k,
            use_rerank=body.use_rerank,
            clip_recall_k=body.clip_recall_k,
            final_top_k=body.final_top_k,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Video search failed: {exc}",
        )

    results = payload.get("results", [])
    pipeline = payload.get("pipeline")
    biometric = payload.get("biometric_handoff")
    message = None

    if not results:
        message = (
            "No matching frames found. Upload and index a video first, "
            "or try a different query."
        )
    elif body.use_rerank and pipeline and pipeline.get("rerank_skipped"):
        message = (
            "LLaVA re-rank unavailable (Ollama tunnel not reachable). "
            "Showing CLIP results only."
        )

    if biometric and biometric.get("status") == "pending_biometric":
        note = (
            f" Biometric handoff queued for {len(biometric.get('frame_ids') or [])} "
            "frame(s) → Person C."
        )
        message = ((message or "") + note).strip()

    return VideoSearchOut(
        query=query,
        total=len(results),
        results=[VideoSearchHit(**hit) for hit in results],
        message=message,
        pipeline=pipeline,
        biometric_handoff=biometric,
    )


@router.post("/text", response_model=TextSearchOut)
def search_text(
    case_id: str,
    body: TextSearchIn,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Phase 7 — unified text search: Person D Page Index (docs) + transcript Qdrant."""
    get_case_or_404(case_id, current_investigator.id, db)
    query = body.query.strip()

    try:
        payload = run_text_search(case_id, query, top_k=body.top_k)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Text search failed: {exc}",
        )

    results = payload.get("results", [])
    pipeline = payload.get("pipeline") or {}
    message = None
    if not results:
        message = (
            "No text matches. Upload a PDF/TXT/CSV (Page Index) and/or indexed audio "
            "(transcripts), then try keywords from the document or speech."
        )
    elif pipeline.get("page_index_hits") or pipeline.get("transcript_hits"):
        message = (
            f"Merged results — docs: {pipeline.get('page_index_hits', 0)}, "
            f"transcripts: {pipeline.get('transcript_hits', 0)}."
        )

    return TextSearchOut(
        query=query,
        total=len(results),
        results=[TextSearchHit(**hit) for hit in results],
        message=message,
        pipeline=pipeline,
    )
