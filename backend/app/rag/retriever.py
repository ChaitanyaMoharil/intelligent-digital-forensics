"""fetch_context(case_id, query) — used by Chat Manager + Vector agent.

Person D will replace this with Page Index / full RAG.
Until then, Person B provides a temporary transcript→Qdrant implementation
so the Vector agent and team can integrate against a stable function signature.
"""

from typing import Any, Dict, List


def fetch_context(case_id: str, query: str, top_k: int = 8) -> List[Dict[str, Any]]:
    """
    Return ranked context chunks for a case query.

    Contract (stable for D to reimplement):
      [{
        "text": str,
        "score" | "confidence": float,
        "evidence_id": str,
        "claim": str (optional),
        "start_ms": int (optional),
        "chunk_id": str (optional),
        "source": str,
        "metadata": dict (optional),
      }, ...]
    """
    # Temporary B path — do not import D's page_index here
    from app.agents.vector_intelligence_agent.text_search import search_text_chunks

    hits = search_text_chunks(case_id, query, top_k=top_k)
    return [
        {
            "text": h.get("text", ""),
            "score": h.get("confidence", 0.0),
            "confidence": h.get("confidence", 0.0),
            "evidence_id": h.get("evidence_id", ""),
            "claim": h.get("claim"),
            "start_ms": h.get("start_ms"),
            "end_ms": h.get("end_ms"),
            "chunk_id": h.get("chunk_id"),
            "source": "b_temp_text_chunks",
            "metadata": h.get("metadata") or {},
        }
        for h in hits
    ]
