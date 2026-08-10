import os
import tempfile
import json
from sqlalchemy.orm import Session
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.core.minio_client import minio_client, EVIDENCE_BUCKET
from app.core.celery_app import celery_app

@celery_app.task(bind=True, max_retries=3)
def process_audio(self, evidence_id: str):
    db: Session = SessionLocal()
    try:
        evidence = db.query(EvidenceFile).filter(
            EvidenceFile.id == evidence_id
        ).first()
        if not evidence:
            return {"error": "Evidence not found"}

        evidence.processing_status = "processing"
        db.commit()

        with tempfile.TemporaryDirectory() as tmpdir:
            # Download audio from MinIO
            audio_path = os.path.join(tmpdir, "input_audio")
            minio_client.fget_object(
                EVIDENCE_BUCKET,
                evidence.minio_path,
                audio_path
            )

            # Transcribe with Whisper
            import whisper
            model = whisper.load_model("base")
            result = model.transcribe(
                audio_path,
                word_timestamps=True,
                verbose=False
            )

            full_text = result["text"].strip()
            language = result.get("language", "unknown")

            # Save transcript to PostgreSQL
            from app.models.transcript import Transcript, TranscriptSegment
            transcript = Transcript(
                evidence_file_id=evidence_id,
                full_text=full_text,
                language=language
            )
            db.add(transcript)
            db.flush()

            # Save individual segments with timestamps
            segments_stored = []
            for segment in result.get("segments", []):
                seg = TranscriptSegment(
                    transcript_id=transcript.id,
                    start_ms=int(segment["start"] * 1000),
                    end_ms=int(segment["end"] * 1000),
                    speaker_label="Speaker A",
                    text=segment["text"].strip()
                )
                db.add(seg)
                segments_stored.append({
                    "start_ms": seg.start_ms,
                    "end_ms": seg.end_ms,
                    "text": seg.text
                })

            db.commit()

            evidence.processing_status = "done"
            db.commit()

            from app.agents.vector_intelligence_agent.text_indexer import (
                index_transcript_segments,
            )
            index_transcript_segments.delay(str(evidence_id))

            return {
                "status": "success",
                "evidence_id": evidence_id,
                "language": language,
                "segments_extracted": len(segments_stored),
                "full_text_preview": full_text[:200],
                "text_indexing_queued": True,
            }

    except Exception as e:
        db.rollback()
        evidence = db.query(EvidenceFile).filter(
            EvidenceFile.id == evidence_id
        ).first()
        if evidence:
            evidence.processing_status = "failed"
            db.commit()
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()