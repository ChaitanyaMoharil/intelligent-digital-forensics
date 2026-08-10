"""Frame listing helpers for Video Intelligence. [Person B]

Ingestion (FFmpeg) stays in app.agents.video_processor.
This module only reads stored frames from Postgres (+ MinIO URLs).
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.frame import Frame


def list_frames_for_evidence(db: Session, evidence_id: str) -> List[Frame]:
    return (
        db.query(Frame)
        .filter(Frame.evidence_file_id == evidence_id)
        .order_by(Frame.frame_number.asc())
        .all()
    )


def frames_to_dicts(
    frames: List[Frame],
    *,
    include_preview_url: bool = True,
) -> List[dict]:
    result = []
    for frame in frames:
        item = {
            "id": str(frame.id),
            "evidence_file_id": str(frame.evidence_file_id),
            "frame_number": frame.frame_number,
            "timestamp_ms": frame.timestamp_ms,
            "minio_path": frame.minio_path,
            "qdrant_vector_id": frame.qdrant_vector_id,
            "indexed": bool(frame.qdrant_vector_id),
            "preview_url": None,
        }
        result.append(item)
    return result


def count_indexed_frames(db: Session, evidence_id: str) -> int:
    return (
        db.query(Frame)
        .filter(
            Frame.evidence_file_id == evidence_id,
            Frame.qdrant_vector_id.isnot(None),
        )
        .count()
    )
