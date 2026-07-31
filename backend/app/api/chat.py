"""
Layer 2 — Chat API Router
Endpoints:
  POST /chat/{case_id}          → main chat endpoint
  GET  /chat/{case_id}/history  → fetch conversation history
  DELETE /chat/{case_id}/history → clear history (e.g. case archived)
  GET  /chat/health             → Ollama health check
  POST /chat/model/pull         → trigger model pull
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.case import Case
from app.models.evidence import EvidenceFile
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator
from app.core.chat_manager import process_chat_message
from app.core.chat_history import get_history, clear_history
from app.core.ollama_client import is_ollama_ready, pull_model_if_needed
from app.core.audit import log_action

router = APIRouter(prefix="/chat", tags=["Chat — Layer 2"])


# ── Schemas ────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    include_evidence_context: bool = True   # auto-load evidence list for context


class AgentTask(BaseModel):
    agent: str
    task: str
    query: str
    priority: str


class ChatResponse(BaseModel):
    case_id: str
    message_id: str
    answer: str
    intent: str
    confidence: float
    agent_tasks: list[AgentTask]
    entities: dict
    follow_up_questions: list[str]
    routing_hint: str
    model: str
    timestamp: str


class HistoryMessage(BaseModel):
    role: str
    content: str


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.post("/{case_id}", response_model=ChatResponse)
async def chat(
    case_id: str,
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """
    Main chat endpoint. Accepts a natural language message from the investigator,
    runs it through the LLaMA Chat Manager, and returns a structured response
    with intent classification and agent task routing.
    """

    # 1. Verify the case belongs to this investigator
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id,
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # 2. Optionally load evidence list for context
    evidence_summary = None
    if payload.include_evidence_context:
        evidence_rows = db.query(EvidenceFile).filter(
            EvidenceFile.case_id == case_id
        ).all()
        evidence_summary = [
            {
                "id": str(e.id),
                "file_type": e.file_type,
                "original_filename": e.original_filename,
            }
            for e in evidence_rows
        ]

    # 3. Run through chat manager
    try:
        result = await process_chat_message(
            message=payload.message,
            case_id=str(case.id),
            case={
                "case_number": case.case_number,
                "title": case.title,
                "suspect_name": case.suspect_name,
                "status": case.status,
            },
            investigator_name=current_investigator.full_name or current_investigator.username,
            evidence_summary=evidence_summary,
        )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"LLM service unavailable: {str(e)}. Is Ollama running with llama3.1:8b?",
        )

    # 4. Audit log
    log_action(
        db=db,
        action="CHAT_QUERY",
        investigator_id=current_investigator.id,
        case_id=case_id,
        details={
            "intent": result["intent"],
            "confidence": result["confidence"],
            "message_preview": payload.message[:100],
        },
        ip_address=request.client.host,
    )

    return ChatResponse(**result)


@router.get("/{case_id}/history", response_model=list[HistoryMessage])
def get_chat_history(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Return the full conversation history for a case."""
    # Verify case ownership
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id,
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    history = get_history(str(case.id))
    return [HistoryMessage(**msg) for msg in history]


@router.delete("/{case_id}/history", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_history(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Clear conversation history for a case."""
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id,
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    clear_history(str(case.id))
    log_action(
        db=db,
        action="CHAT_HISTORY_CLEARED",
        investigator_id=current_investigator.id,
        case_id=case_id,
        details={},
        ip_address=None,
    )


@router.get("/health", tags=["System"])
async def chat_health():
    """Check whether Ollama is running and the model is loaded."""
    ready = await is_ollama_ready()
    return {
        "ollama_ready": ready,
        "model": "llama3.1:8b",
        "status": "ready" if ready else "model_not_loaded",
    }


@router.post("/model/pull", tags=["System"])
async def pull_model():
    """Trigger model download if not already present."""
    result = await pull_model_if_needed()
    return result