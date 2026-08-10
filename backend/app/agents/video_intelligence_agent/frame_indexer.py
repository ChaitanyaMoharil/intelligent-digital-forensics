"""Celery task: CLIP-embed extracted frames and upsert into Qdrant. [Person B]"""

import os
import tempfile
from sqlalchemy.orm import Session
from qdrant_client.http import models as qm

from app.core.celery_app import celery_app
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.models.frame import Frame
from app.core.minio_client import minio_client, EVIDENCE_BUCKET
from app.core.qdrant_client import ensure_video_frames_collection, get_qdrant_client
from app.agents.video_intelligence_agent.clip_embed import embed_image_bytes


@celery_app.task(bind=True, max_retries=3)
def index_video_frames(self, evidence_id: str):
    db: Session = SessionLocal()
    try:
        evidence = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if not evidence:
            return {"error": "Evidence not found"}
        if evidence.file_type != "video":
            return {"error": "Not a video evidence file"}

        evidence.processing_status = "indexing"
        db.commit()

        frames = (
            db.query(Frame)
            .filter(Frame.evidence_file_id == evidence_id)
            .order_by(Frame.frame_number.asc())
            .all()
        )
        if not frames:
            evidence.processing_status = "done"
            db.commit()
            return {"status": "skipped", "reason": "no frames"}

        collection = ensure_video_frames_collection(str(evidence.case_id))
        client = get_qdrant_client()
        indexed = 0

        for frame in frames:
            if frame.qdrant_vector_id:
                indexed += 1
                continue

            with tempfile.TemporaryDirectory() as tmpdir:
                local_path = os.path.join(tmpdir, "frame.jpg")
                minio_client.fget_object(
                    EVIDENCE_BUCKET,
                    frame.minio_path,
                    local_path,
                )
                with open(local_path, "rb") as f:
                    image_bytes = f.read()

            vector = embed_image_bytes(image_bytes)
            point_id = str(frame.id)

            client.upsert(
                collection_name=collection,
                points=[
                    qm.PointStruct(
                        id=point_id,
                        vector=vector,
                        payload={
                            "frame_id": point_id,
                            "evidence_id": str(evidence.id),
                            "case_id": str(evidence.case_id),
                            "frame_number": frame.frame_number,
                            "timestamp_ms": frame.timestamp_ms,
                            "minio_path": frame.minio_path,
                        },
                    )
                ],
            )
            frame.qdrant_vector_id = point_id
            indexed += 1
            db.commit()

        evidence.processing_status = "indexed"
        db.commit()
        return {
            "status": "success",
            "evidence_id": evidence_id,
            "frames_indexed": indexed,
            "collection": collection,
        }

    except Exception as e:
        evidence = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if evidence:
            # Frames may already exist — don't mark whole ingest as failed
            evidence.processing_status = "index_failed"
            db.commit()
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()
