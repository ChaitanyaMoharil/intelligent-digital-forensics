# backend/app/rag/service.py
"""
Vectorless RAG service — operates on document-type evidence only
(evidence_files.extracted_text). Video/audio transcript segments are
owned by the Vector Intelligence Agent (Qdrant-based), not this module.
"""
from sqlalchemy.orm import Session
from app.models.evidence import EvidenceFile
from app.rag.page_index import build_page_index
from app.rag.retriever import fetch_context
from typing import List


def get_case_context(case_id: str, query: str, db: Session, top_k: int = 5) -> List[dict]:
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.case_id == case_id,
        EvidenceFile.extracted_text.isnot(None)
    ).all()

    evidence_texts = [
        {"evidence_id": str(e.id), "filename": e.original_filename, "text": e.extracted_text}
        for e in evidence
    ]

    nodes = build_page_index(case_id, evidence_texts)
    return fetch_context(case_id, query, nodes, top_k=top_k)