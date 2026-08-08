# backend/app/rag/retriever.py
"""
Vectorless RAG — Retriever
Keyword/term-overlap scoring against PageNode chunks. No embeddings.
"""
from typing import List, Dict
import re
from app.rag.page_index import PageNode


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _score(query_tokens: set, node: PageNode) -> float:
    node_tokens = _tokenize(node.text) | _tokenize(node.summary) | _tokenize(node.title)
    if not node_tokens:
        return 0.0
    overlap = query_tokens & node_tokens
    return len(overlap) / max(len(query_tokens), 1)


def fetch_context(case_id: str, query: str, nodes: List[PageNode], top_k: int = 5) -> List[Dict]:
    """
    nodes: the PageNode list for this case (from build_page_index, loaded from wherever
           you persist it — DB or in-memory for now).
    Returns: [{"source_evidence_id": str, "text": str, "score": float, "node_id": str}, ...]
    """
    query_tokens = _tokenize(query)
    scored = [(n, _score(query_tokens, n)) for n in nodes if n.case_id == case_id]
    scored = [pair for pair in scored if pair[1] > 0]
    scored.sort(key=lambda pair: pair[1], reverse=True)

    return [
        {
            "source_evidence_id": n.evidence_id,
            "text": n.text,
            "score": round(score, 3),
            "node_id": n.node_id,
        }
        for n, score in scored[:top_k]
    ]