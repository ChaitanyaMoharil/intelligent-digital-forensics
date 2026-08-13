"""CLIP semantic search + optional LLaVA re-rank. [Person B — Phases 3–4]"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Tuple

from app.core.celery_app import celery_app
from app.core.qdrant_client import get_qdrant_client, video_frames_collection_name
from app.agents.video_intelligence_agent.clip_embed import embed_text
from app.agents.video_intelligence_agent.llava_rerank import rerank_frames
from app.contracts.finding import Finding


def _clip_search(case_id: str, query: str, limit: int) -> List[Dict[str, Any]]:
    collection = video_frames_collection_name(case_id)
    client = get_qdrant_client()

    existing = {c.name for c in client.get_collections().collections}
    if collection not in existing:
        return []

    query_vector = embed_text(query.strip())
    hits = client.search(
        collection_name=collection,
        query_vector=query_vector,
        limit=limit,
        with_payload=True,
    )

    results: List[Dict[str, Any]] = []
    for rank, hit in enumerate(hits, start=1):
        payload = hit.payload or {}
        score = float(hit.score or 0.0)
        confidence = max(0.0, min(1.0, score))
        frame_number = payload.get("frame_number", 0)
        timestamp_ms = payload.get("timestamp_ms", 0)
        evidence_id = payload.get("evidence_id", "")
        frame_id = payload.get("frame_id", str(hit.id))

        results.append(
            {
                "rank": rank,
                "frame_id": frame_id,
                "evidence_id": evidence_id,
                "frame_number": frame_number,
                "timestamp_ms": timestamp_ms,
                "confidence": round(confidence, 4),
                "claim": (
                    f'Frame #{frame_number} at {timestamp_ms / 1000:.1f}s '
                    f'matches "{query}" (CLIP {confidence:.2f})'
                ),
                "metadata": {
                    "rank": rank,
                    "qdrant_score": score,
                    "minio_path": payload.get("minio_path"),
                    "clip_score": confidence,
                },
            }
        )

    return results


def search_video_frames(
    case_id: str,
    query: str,
    top_k: int = 10,
    *,
    use_rerank: bool = False,
    clip_recall_k: int = 50,
    final_top_k: int = 5,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Search indexed frames; optionally LLaVA re-rank CLIP candidates."""
    pipeline: Dict[str, Any] = {"query": query, "use_rerank": use_rerank}

    if use_rerank:
        clip_hits = _clip_search(case_id, query, limit=clip_recall_k)
        results, rerank_meta = rerank_frames(clip_hits, query, top_k=final_top_k)
        pipeline.update(rerank_meta)
        return results, pipeline

    hits = _clip_search(case_id, query, limit=top_k)
    pipeline.update(
        {
            "pipeline": "clip",
            "clip_candidates": len(hits),
            "final_count": len(hits),
            "rerank_skipped": True,
        }
    )
    return hits, pipeline


def hits_to_findings(case_id: str, subtask_id: str, hits: List[Dict[str, Any]]) -> List[Finding]:
    findings: List[Finding] = []
    for hit in hits:
        findings.append(
            Finding(
                id=str(uuid.uuid4()),
                case_id=case_id,
                subtask_id=subtask_id,
                agent_name="video",
                claim=hit["claim"],
                confidence=hit["confidence"],
                source_evidence_ids=[hit["evidence_id"]] if hit.get("evidence_id") else [],
                timestamp_ms=hit.get("timestamp_ms"),
                metadata=hit.get("metadata", {}),
            )
        )
    return findings


@celery_app.task(name="app.agents.video_intelligence_agent.video_search.search_video")
def search_video_task(
    case_id: str,
    query: str,
    top_k: int = 10,
    use_rerank: bool = False,
    clip_recall_k: int = 50,
    final_top_k: int = 5,
) -> dict:
    hits, pipeline = search_video_frames(
        case_id,
        query,
        top_k=top_k,
        use_rerank=use_rerank,
        clip_recall_k=clip_recall_k,
        final_top_k=final_top_k,
    )

    # Phase 6 — biometric handoff (Person C consumes later)
    biometric = None
    try:
        from app.agents.video_intelligence_agent.biometric_handoff import (
            select_frames_for_handoff,
            handoff_to_biometric,
        )

        frames = select_frames_for_handoff(hits, query)
        if frames:
            biometric = handoff_to_biometric(
                case_id,
                [f["frame_id"] for f in frames],
                query=query,
                frames=frames,
            )
            pipeline["biometric_handoff"] = {
                "queued": True,
                "ran": biometric.get("status") == "completed",
                "frame_count": len(frames),
                "status": biometric.get("status"),
                "finding_count": biometric.get("finding_count", 0),
            }
            for hit in hits:
                if hit.get("frame_id") in {f["frame_id"] for f in frames}:
                    hit.setdefault("metadata", {})["biometric_handoff"] = True
    except Exception as exc:
        pipeline["biometric_handoff"] = {"queued": False, "error": str(exc)}

    return {
        "query": query,
        "results": hits,
        "total": len(hits),
        "pipeline": pipeline,
        "biometric_handoff": biometric,
    }
