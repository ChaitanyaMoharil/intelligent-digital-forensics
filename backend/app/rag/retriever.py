"""Unified retriever — Person D vectorless Page Index + Person B transcript Qdrant.

Signatures:
  fetch_context(case_id, query, nodes, top_k=5)  → Person D RAG (docs only)
  fetch_context(case_id, query, top_k=8)         → Phase 7 unified (docs + transcripts)

When nodes is provided, scores Page Index nodes (documents) only — preserves D's API.
When nodes is omitted, loads document Page Index from DB (if available) and merges
with Whisper transcript chunks from Qdrant.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import re

from app.rag.page_index import PageNode


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _score_node(query_tokens: set, node: PageNode) -> float:
    node_tokens = _tokenize(node.text) | _tokenize(node.summary) | _tokenize(node.title)
    if not node_tokens:
        return 0.0
    overlap = query_tokens & node_tokens
    return len(overlap) / max(len(query_tokens), 1)


def _fetch_from_page_index(
    case_id: str,
    query: str,
    nodes: List[PageNode],
    top_k: int,
) -> List[Dict[str, Any]]:
    query_tokens = _tokenize(query)
    scored = [(n, _score_node(query_tokens, n)) for n in nodes if n.case_id == case_id]
    scored = [pair for pair in scored if pair[1] > 0]
    scored.sort(key=lambda pair: pair[1], reverse=True)

    return [
        {
            "source_evidence_id": n.evidence_id,
            "evidence_id": n.evidence_id,
            "text": n.text,
            "score": round(score, 3),
            "confidence": round(score, 3),
            "node_id": n.node_id,
            "chunk_id": n.node_id,
            "source": "page_index",
            "claim": f'Document match ({score:.2f}): "{(n.text or "")[:180]}"',
            "metadata": {
                "node_id": n.node_id,
                "title": getattr(n, "title", None),
                "source": "page_index",
            },
            "start_ms": None,
            "end_ms": None,
            "speaker_label": None,
            "segment_id": None,
            "transcript_id": None,
        }
        for n, score in scored[:top_k]
    ]


def _fetch_from_transcripts(case_id: str, query: str, top_k: int) -> List[Dict[str, Any]]:
    from app.agents.vector_intelligence_agent.text_search import search_text_chunks

    hits = search_text_chunks(case_id, query, top_k=top_k)
    return [
        {
            "source_evidence_id": h.get("evidence_id", ""),
            "evidence_id": h.get("evidence_id", ""),
            "text": h.get("text", ""),
            "score": h.get("confidence", 0.0),
            "confidence": h.get("confidence", 0.0),
            "claim": h.get("claim"),
            "start_ms": h.get("start_ms"),
            "end_ms": h.get("end_ms"),
            "chunk_id": h.get("chunk_id"),
            "source": "transcript_chunks",
            "metadata": {
                **(h.get("metadata") or {}),
                "source": "transcript_chunks",
            },
            "speaker_label": h.get("speaker_label"),
            "segment_id": h.get("segment_id"),
            "transcript_id": h.get("transcript_id"),
        }
        for h in hits
    ]


def _load_page_nodes_from_db(case_id: str) -> List[PageNode]:
    """Build Page Index nodes from evidence.extracted_text (Person D)."""
    from app.db.database import SessionLocal
    from app.models.evidence import EvidenceFile
    from app.rag.page_index import build_page_index

    db = SessionLocal()
    try:
        evidence = (
            db.query(EvidenceFile)
            .filter(
                EvidenceFile.case_id == case_id,
                EvidenceFile.extracted_text.isnot(None),
            )
            .all()
        )
        evidence_texts = [
            {
                "evidence_id": str(e.id),
                "filename": e.original_filename,
                "text": e.extracted_text,
            }
            for e in evidence
            if e.extracted_text and e.extracted_text.strip()
        ]
        if not evidence_texts:
            return []
        return build_page_index(case_id, evidence_texts)
    except Exception:
        return []
    finally:
        db.close()


def _merge_by_confidence(
    doc_hits: List[Dict[str, Any]],
    transcript_hits: List[Dict[str, Any]],
    top_k: int,
) -> List[Dict[str, Any]]:
    merged = list(doc_hits) + list(transcript_hits)
    merged.sort(key=lambda h: float(h.get("confidence") or 0.0), reverse=True)
    return merged[:top_k]


def fetch_context(
    case_id: str,
    query: str,
    nodes: Optional[List[PageNode]] = None,
    top_k: int = 8,
) -> List[Dict[str, Any]]:
    """
    Person D (rag.service): pass nodes from build_page_index → docs only.
    Person B Phase 7 (Vector agent): omit nodes → docs Page Index + transcript Qdrant.
    """
    if nodes is not None:
        return _fetch_from_page_index(case_id, query, nodes, top_k)

    # Phase 7 unified retrieval
    doc_hits: List[Dict[str, Any]] = []
    try:
        page_nodes = _load_page_nodes_from_db(case_id)
        if page_nodes:
            # Fetch extra so merge still has room after combining modalities
            doc_hits = _fetch_from_page_index(case_id, query, page_nodes, top_k=top_k)
    except Exception:
        doc_hits = []

    transcript_hits: List[Dict[str, Any]] = []
    try:
        transcript_hits = _fetch_from_transcripts(case_id, query, top_k=top_k)
    except Exception:
        transcript_hits = []

    return _merge_by_confidence(doc_hits, transcript_hits, top_k)
