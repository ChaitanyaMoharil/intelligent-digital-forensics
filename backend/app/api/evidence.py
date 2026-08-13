from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.ingestion.celery_tasks import process_video, process_audio
from app.db.database import get_db
from app.models.evidence import EvidenceFile
from app.models.case import Case
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import hashlib
import uuid
import os

from app.models.frame import Frame
from app.core.minio_client import minio_client, EVIDENCE_BUCKET, upload_file_to_minio, get_file_url
from app.core.audit import log_action
from app.core.task_dispatch import queue_index_video_frames, queue_index_transcript
from app.agents.video_intelligence_agent.frame_extractor import (
    list_frames_for_evidence,
    frames_to_dicts,
    count_indexed_frames,
)
from app.rag.text_extract import extract_text_from_bytes

router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["Evidence"])

# ── Allowed file types ──
ALLOWED_TYPES = {
    "video/mp4": "video",
    "video/x-msvideo": "video",
    "video/quicktime": "video",
    "video/x-matroska": "video",
    "audio/mpeg": "audio",
    "audio/wav": "audio",
    "audio/x-wav": "audio",
    "audio/mp4": "audio",
    "audio/aac": "audio",
    "image/jpeg": "image",
    "image/png": "image",
    "image/bmp": "image",
    "application/pdf": "document",
    "text/plain": "document",
    "text/csv": "document",
}


class EvidenceOut(BaseModel):
    id: str
    case_id: str
    original_filename: str
    file_type: str
    minio_path: str
    sha256_hash: str
    file_size_bytes: int
    processing_status: str
    frame_count: int = 0
    indexed_frame_count: int = 0
    has_extracted_text: bool = False
    evidence_role: Optional[str] = "auto"
    ingested_at: datetime


class EvidenceWithUrl(EvidenceOut):
    download_url: Optional[str] = None


class FrameOut(BaseModel):
    id: str
    evidence_file_id: str
    frame_number: int
    timestamp_ms: int
    minio_path: str
    qdrant_vector_id: Optional[str] = None
    indexed: bool = False
    preview_url: Optional[str] = None


def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == investigator_id
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


def evidence_to_out(db: Session, evidence: EvidenceFile) -> EvidenceOut:
    frame_count = 0
    indexed_count = 0
    if evidence.file_type == "video":
        frames = list_frames_for_evidence(db, str(evidence.id))
        frame_count = len(frames)
        indexed_count = count_indexed_frames(db, str(evidence.id))
    return EvidenceOut(
        id=str(evidence.id),
        case_id=str(evidence.case_id),
        original_filename=evidence.original_filename,
        file_type=evidence.file_type,
        minio_path=evidence.minio_path,
        sha256_hash=evidence.sha256_hash,
        file_size_bytes=evidence.file_size_bytes or 0,
        processing_status=evidence.processing_status or "pending",
        frame_count=frame_count,
        indexed_frame_count=indexed_count,
        has_extracted_text=bool(evidence.extracted_text and str(evidence.extracted_text).strip()),
        evidence_role=getattr(evidence, "evidence_role", None) or "auto",
        ingested_at=evidence.ingested_at,
    )


@router.post("/", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    case_id: str,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)

    content_type = file.content_type or "application/octet-stream"
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"File type '{content_type}' not allowed. "
                "Supported: video, audio, image, pdf, text, csv"
            ),
        )

    file_data = await file.read()
    sha256 = hashlib.sha256(file_data).hexdigest()
    file_size = len(file_data)
    extracted = extract_text_from_bytes(file_data, ALLOWED_TYPES[content_type], file.filename)

    existing = db.query(EvidenceFile).filter(
        EvidenceFile.case_id == case_id,
        EvidenceFile.sha256_hash == sha256,
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This file already exists in the case (hash match). "
                f"Evidence ID: {existing.id}"
            ),
        )

    file_ext = os.path.splitext(file.filename or "")[1].lower()
    file_type = ALLOWED_TYPES[content_type]
    minio_path = f"cases/{case_id}/{file_type}/{uuid.uuid4()}{file_ext}"

    upload_file_to_minio(file_data, minio_path, content_type)

    name_lower = (file.filename or "").lower()
    auto_role = "auto"
    if file_type == "image":
        if any(h in name_lower for h in ("suspect", "reference", "mugshot", "probe", "id_photo")):
            auto_role = "suspect"
        else:
            auto_role = "scene"

    evidence = EvidenceFile(
        case_id=case_id,
        original_filename=file.filename,
        file_type=file_type,
        minio_path=minio_path,
        sha256_hash=sha256,
        file_size_bytes=file_size,
        processing_status="pending",
        extracted_text=extracted,
        evidence_role=auto_role,
    )
    db.add(evidence)
    db.commit()

    if file_type == "video":
        process_video.delay(str(evidence.id))
    elif file_type == "audio":
        process_audio.delay(str(evidence.id))
    else:
        evidence.processing_status = "done"
        db.commit()

    db.refresh(evidence)
    log_action(
        db=db,
        action="EVIDENCE_UPLOADED",
        investigator_id=current_investigator.id,
        case_id=case_id,
        details={
            "filename": file.filename,
            "file_type": file_type,
            "sha256": sha256,
            "size_bytes": file_size,
        },
        ip_address=request.client.host,
    )
    return evidence_to_out(db, evidence)


@router.get("/", response_model=List[EvidenceOut])
def list_evidence(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.case_id == case_id)
        .order_by(EvidenceFile.ingested_at.desc())
        .all()
    )
    return [evidence_to_out(db, f) for f in files]


class EvidenceRoleIn(BaseModel):
    evidence_role: str


@router.patch("/{evidence_id}/role", response_model=EvidenceOut)
def set_evidence_role(
    case_id: str,
    evidence_id: str,
    body: EvidenceRoleIn,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    role = (body.evidence_role or "").strip().lower()
    if role not in ("suspect", "scene", "auto"):
        raise HTTPException(status_code=400, detail="evidence_role must be suspect, scene, or auto")

    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if evidence.file_type != "image":
        raise HTTPException(status_code=400, detail="Only images can be marked suspect/scene")

    evidence.evidence_role = role
    db.commit()
    db.refresh(evidence)
    return evidence_to_out(db, evidence)


@router.get("/{evidence_id}", response_model=EvidenceWithUrl)
def get_evidence(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    base = evidence_to_out(db, evidence)
    return EvidenceWithUrl(
        **base.model_dump(),
        download_url=get_file_url(evidence.minio_path),
    )


@router.get("/{evidence_id}/frames", response_model=List[FrameOut])
def list_evidence_frames(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    frames = list_frames_for_evidence(db, evidence_id)
    return [FrameOut(**item) for item in frames_to_dicts(frames)]


@router.get("/{evidence_id}/frames/{frame_id}/preview")
def get_frame_preview(
    case_id: str,
    evidence_id: str,
    frame_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Stream a frame JPEG through the API (auth-safe; works with Docker MinIO)."""
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    frame = db.query(Frame).filter(
        Frame.id == frame_id,
        Frame.evidence_file_id == evidence_id,
    ).first()
    if not frame:
        raise HTTPException(status_code=404, detail="Frame not found")

    try:
        obj = minio_client.get_object(EVIDENCE_BUCKET, frame.minio_path)
        data = obj.read()
        obj.close()
        obj.release_conn()
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Frame image not found in storage: {exc}")

    return Response(content=data, media_type="image/jpeg")


@router.post("/{evidence_id}/process", status_code=status.HTTP_202_ACCEPTED)
def reprocess_evidence(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Re-queue video/audio extraction (use when stuck on pending/failed)."""
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    evidence.processing_status = "pending"
    db.commit()

    if evidence.file_type == "video":
        process_video.delay(str(evidence.id))
    elif evidence.file_type == "audio":
        process_audio.delay(str(evidence.id))
    else:
        evidence.processing_status = "done"
        db.commit()
        return {"status": "noop", "message": "Only video/audio are processed in background"}

    return {"status": "processing_queued", "evidence_id": str(evidence.id)}


@router.post("/{evidence_id}/index", status_code=status.HTTP_202_ACCEPTED)
def reindex_evidence_frames(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Manually (re)queue CLIP → Qdrant indexing for a video evidence file."""
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if evidence.file_type != "video":
        raise HTTPException(status_code=400, detail="Only video evidence can be indexed")

    frames = list_frames_for_evidence(db, evidence_id)
    if not frames:
        raise HTTPException(
            status_code=400,
            detail="No frames extracted yet — wait until status is done/indexed",
        )

    # Clear vector ids so indexer re-embeds
    for frame in frames:
        frame.qdrant_vector_id = None
    evidence.processing_status = "indexing"
    db.commit()
    queue_index_video_frames(str(evidence.id))
    return {
        "status": "indexing_queued",
        "evidence_id": str(evidence.id),
        "frame_count": len(frames),
    }


@router.post("/{evidence_id}/index-text", status_code=status.HTTP_202_ACCEPTED)
def reindex_evidence_transcript(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Manually (re)queue transcript → Qdrant indexing for audio evidence."""
    from app.models.transcript import Transcript, TranscriptSegment

    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
    if evidence.file_type != "audio":
        raise HTTPException(status_code=400, detail="Only audio evidence can be text-indexed")

    transcript = (
        db.query(Transcript)
        .filter(Transcript.evidence_file_id == evidence_id)
        .order_by(Transcript.created_at.desc())
        .first()
    )
    if not transcript:
        raise HTTPException(
            status_code=400,
            detail="No transcript yet — wait until Whisper processing finishes",
        )

    segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.transcript_id == transcript.id)
        .all()
    )
    for seg in segments:
        seg.qdrant_vector_id = None
    evidence.processing_status = "indexing"
    db.commit()
    queue_index_transcript(str(evidence.id))
    return {
        "status": "text_indexing_queued",
        "evidence_id": str(evidence.id),
        "segment_count": len(segments),
    }


@router.delete("/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id,
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")
    db.delete(evidence)
    db.commit()
