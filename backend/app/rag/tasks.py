"""
Celery tasks for RAG indexing.
Called automatically after evidence upload and after Phase 1 transcript is ready.
"""
from app.core.celery_app import celery_app
from app.db.database import SessionLocal
import logging

logger = logging.getLogger(__name__)


@celery_app.task(name="rag.index_evidence", bind=True, max_retries=3)
def index_evidence_task(self, evidence_id: str):
    """
    Background task: index one evidence file into Qdrant.
    Retries up to 3 times on failure with exponential backoff.
    """
    from app.rag.indexer import index_evidence_file

    db = SessionLocal()
    try:
        result = index_evidence_file(evidence_id=evidence_id, db=db)
        logger.info(f"RAG index task result for {evidence_id}: {result}")
        return result
    except Exception as exc:
        logger.error(f"RAG index task failed for {evidence_id}: {exc}")
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
    finally:
        db.close()


@celery_app.task(name="rag.index_transcript", bind=True, max_retries=3)
def index_transcript_task(self, evidence_id: str):
    """
    Called by Phase 1 Celery worker after Whisper transcription is complete.
    The transcript JSON will have been saved as a new EvidenceFile by Phase 1,
    so this is identical to index_evidence_task — kept separate for clarity.
    """
    return index_evidence_task.apply(args=[evidence_id]).get()