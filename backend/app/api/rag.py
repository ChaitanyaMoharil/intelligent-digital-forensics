# backend/app/api/rag.py
"""GET /cases/{id}/rag-search — Vectorless RAG retrieval (docs only). [Person D]"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator
from app.models.case import Case
from app.rag.service import get_case_context

router = APIRouter(prefix="/cases/{case_id}", tags=["RAG"])


def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = (
        db.query(Case)
        .filter(Case.id == case_id, Case.investigator_id == investigator_id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.get("/rag-search")
def rag_search(
    case_id: str,
    q: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Document-only Page Index search (Person D). Does not include transcripts."""
    get_case_or_404(case_id, current_investigator.id, db)
    return get_case_context(case_id, q, db)
