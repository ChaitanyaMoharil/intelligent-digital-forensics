# backend/app/api/rag.py — 
"""GET /cases/{id}/rag-search — Vectorless RAG retrieval. [Person D]"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.rag.service import get_case_context

router = APIRouter(prefix="/cases/{case_id}", tags=["RAG"])


@router.get("/rag-search")
def rag_search(case_id: str, q: str, db: Session = Depends(get_db)):
    return get_case_context(case_id, q, db)