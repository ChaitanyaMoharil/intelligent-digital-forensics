"""Handoff suspicious frames to Biometric Agent. [Person B — Phase 6]

Does NOT run face match (Person C). Queues a handoff record Person C can consume.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.core.celery_app import celery_app
from app.db.database import SessionLocal
from sqlalchemy import text

FACE_HINT_RE = re.compile(
    r"\b(face|faces|person|people|man|woman|suspect|who|identity|biometric)\b",
    re.I,
)


def query_suggests_biometric(query: str) -> bool:
    return bool(FACE_HINT_RE.search(query or ""))


def select_frames_for_handoff(
    video_hits: List[Dict[str, Any]],
    query: str,
    *,
    max_frames: int = 5,
) -> List[Dict[str, Any]]:
    """Pick frames to hand off — prefer LLaVA-verified hits on face-related queries."""
    if not query_suggests_biometric(query):
        return []

    preferred = [
        h for h in video_hits
        if (h.get("metadata") or {}).get("llava_verified")
        or (h.get("metadata") or {}).get("rerank_stage") == "clip_only"
    ]
    pool = preferred or video_hits
    selected = []
    for hit in pool[:max_frames]:
        selected.append(
            {
                "frame_id": hit.get("frame_id"),
                "evidence_id": hit.get("evidence_id"),
                "frame_number": hit.get("frame_number"),
                "timestamp_ms": hit.get("timestamp_ms"),
                "confidence": hit.get("confidence"),
                "minio_path": (hit.get("metadata") or {}).get("minio_path"),
            }
        )
    return selected


def handoff_to_biometric(
    case_id: str,
    frame_ids: list,
    *,
    query: str = "",
    frames: Optional[List[Dict[str, Any]]] = None,
) -> dict:
    """
    Record a biometric handoff for Person C.

    frame_ids: list of frame UUID strings
    frames: optional rich payloads (evidence_id, timestamp, etc.)
    """
    payload = {
        "case_id": str(case_id),
        "query": query,
        "frame_ids": [str(f) for f in frame_ids],
        "frames": frames or [{"frame_id": str(f)} for f in frame_ids],
        "status": "pending_biometric",
        "target_agent": "biometric",
        "note": "Queued by Person B Video Intelligence — Person C should process",
    }

    # Persist lightly in agent_results for team visibility
    db = SessionLocal()
    try:
        db.execute(
            text(
                """
                INSERT INTO agent_results (case_id, agent_name, query, result, confidence)
                VALUES (CAST(:case_id AS uuid), :agent_name, :query, CAST(:result AS jsonb), :confidence)
                """
            ),
            {
                "case_id": str(case_id),
                "agent_name": "biometric_handoff",
                "query": query or "biometric_handoff",
                "result": __import__("json").dumps(payload),
                "confidence": None,
            },
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        payload["persist_error"] = str(exc)
    finally:
        db.close()

    return payload


@celery_app.task(name="app.agents.video_intelligence_agent.biometric_handoff.queue_handoff")
def queue_biometric_handoff(
    case_id: str,
    query: str,
    frames: List[Dict[str, Any]],
) -> dict:
    frame_ids = [f.get("frame_id") for f in frames if f.get("frame_id")]
    return handoff_to_biometric(case_id, frame_ids, query=query, frames=frames)
