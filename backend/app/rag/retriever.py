"""Unified retriever — Person D vectorless Page Index + Person B transcript Qdrant.

Signatures:
  fetch_context(case_id, query, nodes, top_k=5)  → Person D RAG service
  fetch_context(case_id, query, top_k=8)         → Person B Vector agent (transcripts)

When nodes is provided, scores Page Index nodes (documents).
When nodes is omitted, searches Whisper transcript chunks in Qdrant.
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
            "metadata": {"node_id": n.node_id, "title": getattr(n, "title", None)},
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
            "source": "b_temp_text_chunks",
            "metadata": h.get("metadata") or {},
        }
        for h in hits
    ]


def fetch_context(
    case_id: str,
    query: str,
    nodes: Optional[List[PageNode]] = None,
    top_k: int = 8,
) -> List[Dict[str, Any]]:
    """
    Person D (rag.service): pass nodes from build_page_index.
    Person B (Vector agent): omit nodes → transcript Qdrant search.
    """
    if nodes is not None:
        return _fetch_from_page_index(case_id, query, nodes, top_k)

    try:
        return _fetch_from_transcripts(case_id, query, top_k)
    except Exception:
        return []
