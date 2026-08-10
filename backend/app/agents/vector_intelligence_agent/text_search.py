"""Semantic text search — Phase 7 unified docs (Page Index) + transcripts (Qdrant). [Person B]"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from app.core.celery_app import celery_app
from app.core.qdrant_client import get_qdrant_client, text_chunks_collection_name
from app.agents.vector_intelligence_agent.text_embed import embed_text
from app.contracts.finding import Finding


def search_text_chunks(
    case_id: str,
    query: str,
    top_k: int = 8,
) -> List[Dict[str, Any]]:
    """Transcript-only Qdrant search (used by retriever transcript path)."""
    collection = text_chunks_collection_name(case_id)
    client = get_qdrant_client()

    existing = {c.name for c in client.get_collections().collections}
    if collection not in existing:
        return []

    query_vector = embed_text(query.strip())
    hits = client.search(
        collection_name=collection,
        query_vector=query_vector,
        limit=top_k,
        with_payload=True,
    )

    results: List[Dict[str, Any]] = []
    for rank, hit in enumerate(hits, start=1):
        payload = hit.payload or {}
        score = float(hit.score or 0.0)
        confidence = max(0.0, min(1.0, score))
        text = (payload.get("text") or "").strip()
        preview = text if len(text) <= 220 else text[:217] + "..."
        start_ms = payload.get("start_ms") or 0
        evidence_id = payload.get("evidence_id", "")

        results.append(
            {
                "rank": rank,
                "chunk_id": payload.get("chunk_id", str(hit.id)),
                "segment_id": payload.get("segment_id"),
                "evidence_id": evidence_id,
                "transcript_id": payload.get("transcript_id"),
                "start_ms": start_ms,
                "end_ms": payload.get("end_ms") or 0,
                "speaker_label": payload.get("speaker_label"),
                "text": text,
                "confidence": round(confidence, 4),
                "claim": f'Transcript match ({confidence:.2f}): "{preview}"',
                "metadata": {
                    "rank": rank,
                    "qdrant_score": score,
                    "source": "transcript_chunks",
                    "speaker_label": payload.get("speaker_label"),
                },
            }
        )

    return results


def _normalize_unified_hit(hit: Dict[str, Any], rank: int) -> Dict[str, Any]:
    source = hit.get("source") or (hit.get("metadata") or {}).get("source") or "unknown"
    text = (hit.get("text") or "").strip()
    claim = hit.get("claim") or f'Text match: "{text[:180]}"'
    return {
        "rank": rank,
        "chunk_id": str(hit.get("chunk_id") or hit.get("node_id") or rank),
        "segment_id": hit.get("segment_id"),
        "evidence_id": str(hit.get("evidence_id") or hit.get("source_evidence_id") or ""),
        "transcript_id": hit.get("transcript_id"),
        "start_ms": hit.get("start_ms") or 0,
        "end_ms": hit.get("end_ms") or 0,
        "speaker_label": hit.get("speaker_label"),
        "text": text,
        "confidence": float(hit.get("confidence") or hit.get("score") or 0.0),
        "claim": claim,
        "source": source,
        "metadata": {
            **(hit.get("metadata") or {}),
            "source": source,
            "title": (hit.get("metadata") or {}).get("title"),
        },
    }


def hits_to_findings(case_id: str, subtask_id: str, hits: List[Dict[str, Any]]) -> List[Finding]:
    findings: List[Finding] = []
    for hit in hits:
        findings.append(
            Finding(
                id=str(uuid.uuid4()),
                case_id=case_id,
                subtask_id=subtask_id,
                agent_name="vector",
                claim=hit["claim"],
                confidence=hit["confidence"],
                source_evidence_ids=[hit["evidence_id"]] if hit.get("evidence_id") else [],
                timestamp_ms=hit.get("start_ms") or None,
                metadata=hit.get("metadata", {}),
            )
        )
    return findings


@celery_app.task(name="app.agents.vector_intelligence_agent.text_search.search_text")
def search_text_task(case_id: str, query: str, top_k: int = 8) -> dict:
    """Phase 7 — unified Page Index (docs) + Qdrant transcripts via fetch_context."""
    from app.rag.retriever import fetch_context

    raw = fetch_context(case_id, query.strip(), top_k=top_k)
    hits = [_normalize_unified_hit(h, i) for i, h in enumerate(raw, start=1)]

    doc_count = sum(1 for h in hits if h.get("source") == "page_index")
    transcript_count = sum(1 for h in hits if h.get("source") == "transcript_chunks")

    return {
        "query": query,
        "results": hits,
        "total": len(hits),
        "pipeline": {
            "pipeline": "phase7_unified",
            "page_index_hits": doc_count,
            "transcript_hits": transcript_count,
            "note": "Person D Page Index (docs) + Person B Qdrant transcripts",
        },
    }
