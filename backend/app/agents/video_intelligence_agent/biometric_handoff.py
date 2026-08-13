"""Handoff suspicious frames to Person C Biometric Agent and run the match."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import text

from app.core.celery_app import celery_app
from app.db.database import SessionLocal
from app.contracts.subtask import Subtask
from app.tta.evidence_bind import get_reference_image_ids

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


def _persist_handoff(payload: dict) -> None:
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
                "case_id": str(payload["case_id"]),
                "agent_name": "biometric_handoff",
                "query": payload.get("query") or "biometric_handoff",
                "result": json.dumps(payload),
                "confidence": payload.get("finding_count"),
            },
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        payload["persist_error"] = str(exc)
    finally:
        db.close()


def handoff_to_biometric(
    case_id: str,
    frame_ids: list,
    *,
    query: str = "",
    frames: Optional[List[Dict[str, Any]]] = None,
) -> dict:
    """Queue + run Person C face match on selected video frames."""
    from app.agents.biometric_agent.agent import BiometricAgent

    frame_id_list = [str(f) for f in frame_ids if f]
    reference_ids = get_reference_image_ids(case_id)

    payload: Dict[str, Any] = {
        "case_id": str(case_id),
        "query": query,
        "frame_ids": frame_id_list,
        "frames": frames or [{"frame_id": fid} for fid in frame_id_list],
        "target_agent": "biometric",
        "reference_image_ids": reference_ids,
        "findings": [],
        "finding_count": 0,
        "suspect_count": len(reference_ids),
    }

    if not reference_ids:
        payload["status"] = "skipped_no_reference"
        payload["note"] = "Mark at least one image as Suspect before video→biometric handoff."
        _persist_handoff(payload)
        return payload

    if not frame_id_list:
        payload["status"] = "skipped_no_frames"
        _persist_handoff(payload)
        return payload

    all_findings = []
    for reference_id in reference_ids:
        subtask = Subtask(
            id=str(uuid.uuid4()),
            case_id=str(case_id),
            query=query or "match faces in video frames",
            who=None,
            what="video→biometric handoff",
            when=None,
            where=None,
            why="face-related video query",
            how="biometric",
            target_agent="biometric",
            priority=1,
            context_hints=["source=video_intelligence_handoff"],
            reference_image_id=reference_id,
            target_evidence_ids=frame_id_list,
        )
        all_findings.extend(BiometricAgent().run(subtask))

    payload["findings"] = [finding.model_dump(mode="json") for finding in all_findings]
    payload["finding_count"] = len(all_findings)
    payload["status"] = "completed"
    payload["note"] = (
        f"Video Intelligence handed frames to Biometric Agent "
        f"for {len(reference_ids)} suspect(s)."
    )
    _persist_handoff(payload)
    return payload


@celery_app.task(name="app.agents.video_intelligence_agent.biometric_handoff.queue_handoff")
def queue_biometric_handoff(
    case_id: str,
    query: str,
    frames: List[Dict[str, Any]],
) -> dict:
    frame_ids = [f.get("frame_id") for f in frames if f.get("frame_id")]
    return handoff_to_biometric(case_id, frame_ids, query=query, frames=frames)
