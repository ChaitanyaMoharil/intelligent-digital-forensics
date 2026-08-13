"""
Layer 2 — Chat API Router

Endpoints:
  POST /chat/{case_id}  -> main chat endpoint
  GET  /chat/health     -> Chat Manager health check
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.case import Case
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator
from app.chat_manager.manager import run_chat


router = APIRouter(
    prefix="/chat",
    tags=["Chat - Layer 2"],
)


class ChatRequest(BaseModel):
    message: str
    include_evidence_context: bool = True


class ChatResponse(BaseModel):
    case_id: str
    query: str
    assistant_response: str
    case_context: str
    query_for_tta: str


@router.post("/{case_id}", response_model=ChatResponse)
async def chat(
    case_id: str,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(
        get_current_investigator
    ),
):
    """
    Main Layer 2 chat endpoint.

    The investigator's original query is passed to
    the Chat Manager and preserved as query_for_tta.
    """

    case = (
        db.query(Case)
        .filter(
            Case.id == case_id,
            Case.investigator_id == current_investigator.id,
        )
        .first()
    )

    if not case:
        raise HTTPException(
            status_code=404,
            detail="Case not found",
        )

    try:
        result = await run_chat(
            case_id=str(case.id),
            user_message=payload.message,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Chat Manager unavailable: {str(exc)}",
        )

    return ChatResponse(**result)

@router.get("/health")
async def chat_health():
    return {
        "status": "healthy",
        "service": "chat_manager",
    }