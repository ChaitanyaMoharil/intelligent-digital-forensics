from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

from app.db.database import get_db
from app.models.evidence import EvidenceFile
from app.models.case import Case
from app.models.rag import QueryLog, EvidenceChunk
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator
from app.core.qdrant_client import get_qdrant_client, search_chunks
from app.rag.embedder import embed_query
from app.rag.tasks import index_evidence_task
from app.rag.indexer import index_evidence_file
from app.core.audit import log_action

router = APIRouter(prefix="/rag", tags=["RAG"])


# ── Request / Response schemas ────────────────────────────────────────────────

class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000,
                       description="Natural language query")
    top_k: int = Field(default=5, ge=1, le=20,
                       description="Number of results to return")


class RAGChunkResult(BaseModel):
    score: float
    chunk_text: str
    source: str                     # original_filename
    file_type: str
    evidence_id: str
    page_number: Optional[int] = None
    timestamp_start: Optional[float] = None   # seconds
    timestamp_end: Optional[float] = None
    chunk_index: int


class RAGQueryResponse(BaseModel):
    query: str
    case_id: str
    results: List[RAGChunkResult]
    results_count: int
    query_log_id: str


class IndexStatusOut(BaseModel):
    evidence_id: str
    status: str
    chunk_count: int
    indexed_at: Optional[datetime]
    error_message: Optional[str]


# ── Helper ────────────────────────────────────────────────────────────────────

def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == investigator_id
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/cases/{case_id}/query", response_model=RAGQueryResponse)
def query_rag(
    case_id: str,
    body: RAGQueryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    """
    Main RAG query endpoint.
    Takes a natural language query, returns top-K relevant evidence chunks.
    This is what the TTA (Teammate 3) will call for grounding context.
    """
    get_case_or_404(case_id, current_investigator.id, db)

    # Embed the query
    try:
        query_vector = embed_query(body.query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Embedding failed: {e}")

    # Search Qdrant
    try:
        qdrant = get_qdrant_client()
        raw_results = search_chunks(
            client=qdrant,
            query_vector=query_vector,
            case_id=case_id,
            top_k=body.top_k
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Qdrant search failed: {e}")

    results = [RAGChunkResult(**r) for r in raw_results]

    # Log to PostgreSQL
    results_summary = [
        {"source": r.source, "score": r.score, "page": r.page_number,
         "ts_start": r.timestamp_start}
        for r in results[:3]
    ]
    log_entry = QueryLog(
        case_id=case_id,
        investigator_id=current_investigator.id,
        query_text=body.query,
        top_k=body.top_k,
        results_count=len(results),
        results_summary=results_summary
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    log_action(
        db=db,
        action="RAG_QUERY",
        investigator_id=current_investigator.id,
        case_id=case_id,
        details={"query": body.query, "results_count": len(results)},
        ip_address=request.client.host
    )

    return RAGQueryResponse(
        query=body.query,
        case_id=case_id,
        results=results,
        results_count=len(results),
        query_log_id=str(log_entry.id)
    )


@router.post("/cases/{case_id}/evidence/{evidence_id}/index",
             status_code=202)
def trigger_index(
    case_id: str,
    evidence_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    """
    Manually trigger indexing of a specific evidence file.
    Returns immediately — indexing runs in background via Celery.
    Use this to re-index or to index files that weren't auto-indexed.
    """
    get_case_or_404(case_id, current_investigator.id, db)

    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id
    ).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    # Dispatch Celery task
    index_evidence_task.delay(str(evidence_id))

    return {
        "status": "queued",
        "evidence_id": evidence_id,
        "message": "Indexing started in background"
    }


@router.post("/cases/{case_id}/index-all", status_code=202)
def index_all_evidence(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    """
    Queue indexing for ALL unindexed evidence in a case.
    Useful to bootstrap an existing case that had files before RAG was added.
    """
    get_case_or_404(case_id, current_investigator.id, db)

    # Find all evidence not yet indexed
    already_indexed_ids = {
        str(ec.evidence_id)
        for ec in db.query(EvidenceChunk).filter(
            EvidenceChunk.case_id == case_id,
            EvidenceChunk.status == "indexed"
        ).all()
    }

    all_evidence = db.query(EvidenceFile).filter(
        EvidenceFile.case_id == case_id
    ).all()

    queued = []
    for ev in all_evidence:
        if str(ev.id) not in already_indexed_ids:
            index_evidence_task.delay(str(ev.id))
            queued.append(str(ev.id))

    return {
        "status": "queued",
        "queued_count": len(queued),
        "queued_ids": queued
    }


@router.get("/cases/{case_id}/index-status",
            response_model=List[IndexStatusOut])
def get_index_status(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    """
    Check which evidence files have been indexed and how many chunks each has.
    """
    get_case_or_404(case_id, current_investigator.id, db)

    chunks = db.query(EvidenceChunk).filter(
        EvidenceChunk.case_id == case_id
    ).all()

    return [
        IndexStatusOut(
            evidence_id=str(c.evidence_id),
            status=c.status,
            chunk_count=c.chunk_count,
            indexed_at=c.indexed_at,
            error_message=c.error_message
        )
        for c in chunks
    ]


@router.get("/cases/{case_id}/query-history")
def get_query_history(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    """Return the last 20 RAG queries for this case."""
    get_case_or_404(case_id, current_investigator.id, db)

    logs = db.query(QueryLog).filter(
        QueryLog.case_id == case_id
    ).order_by(QueryLog.created_at.desc()).limit(20).all()

    return [
        {
            "id": str(l.id),
            "query": l.query_text,
            "results_count": l.results_count,
            "created_at": l.created_at,
        }
        for l in logs
    ]