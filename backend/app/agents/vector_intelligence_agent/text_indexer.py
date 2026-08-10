"""Index Whisper transcript segments into Qdrant text_chunks_{case_id}. [Person B — Phase 5]

Temporary until Person D Page Index / RAG replaces this path.
"""

from sqlalchemy.orm import Session
from qdrant_client.http import models as qm

from app.core.celery_app import celery_app
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.models.transcript import Transcript, TranscriptSegment
from app.core.qdrant_client import ensure_text_chunks_collection, get_qdrant_client
from app.agents.vector_intelligence_agent.text_embed import embed_text


@celery_app.task(bind=True, max_retries=3)
def index_transcript_segments(self, evidence_id: str):
    db: Session = SessionLocal()
    try:
        evidence = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if not evidence:
            return {"error": "Evidence not found"}
        if evidence.file_type != "audio":
            return {"error": "Not an audio evidence file"}

        evidence.processing_status = "indexing"
        db.commit()

        transcript = (
            db.query(Transcript)
            .filter(Transcript.evidence_file_id == evidence_id)
            .order_by(Transcript.created_at.desc())
            .first()
        )
        if not transcript:
            evidence.processing_status = "done"
            db.commit()
            return {"status": "skipped", "reason": "no transcript"}

        segments = (
            db.query(TranscriptSegment)
            .filter(TranscriptSegment.transcript_id == transcript.id)
            .order_by(TranscriptSegment.start_ms.asc())
            .all()
        )
        if not segments:
            # Index full text as one chunk
            segments = []

        collection = ensure_text_chunks_collection(str(evidence.case_id))
        client = get_qdrant_client()
        indexed = 0

        if not segments and transcript.full_text:
            point_id = str(transcript.id)
            vector = embed_text(transcript.full_text)
            client.upsert(
                collection_name=collection,
                points=[
                    qm.PointStruct(
                        id=point_id,
                        vector=vector,
                        payload={
                            "chunk_id": point_id,
                            "case_id": str(evidence.case_id),
                            "evidence_id": str(evidence.id),
                            "transcript_id": str(transcript.id),
                            "segment_id": None,
                            "start_ms": 0,
                            "end_ms": 0,
                            "speaker_label": None,
                            "text": transcript.full_text,
                            "source": "transcript_full",
                        },
                    )
                ],
            )
            indexed = 1
        else:
            for seg in segments:
                if seg.qdrant_vector_id:
                    indexed += 1
                    continue
                if not (seg.text or "").strip():
                    continue

                point_id = str(seg.id)
                vector = embed_text(seg.text)
                client.upsert(
                    collection_name=collection,
                    points=[
                        qm.PointStruct(
                            id=point_id,
                            vector=vector,
                            payload={
                                "chunk_id": point_id,
                                "case_id": str(evidence.case_id),
                                "evidence_id": str(evidence.id),
                                "transcript_id": str(transcript.id),
                                "segment_id": point_id,
                                "start_ms": seg.start_ms,
                                "end_ms": seg.end_ms,
                                "speaker_label": seg.speaker_label,
                                "text": seg.text,
                                "source": "transcript_segment",
                            },
                        )
                    ],
                )
                seg.qdrant_vector_id = point_id
                indexed += 1
                db.commit()

        evidence.processing_status = "indexed"
        db.commit()
        return {
            "status": "success",
            "evidence_id": evidence_id,
            "chunks_indexed": indexed,
            "collection": collection,
        }

    except Exception as e:
        evidence = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if evidence:
            evidence.processing_status = "index_failed"
            db.commit()
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()
