"""
PageIndex builder.
Called after evidence upload OR after Phase 1 Celery produces a transcript.

Usage:
    from app.rag.indexer import index_evidence_file
    index_evidence_file(evidence_id, db)
"""
import io
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.evidence import EvidenceFile
from app.models.rag import EvidenceChunk
from app.core.minio_client import minio_client, EVIDENCE_BUCKET
from app.core.qdrant_client import get_qdrant_client, upsert_chunks
from app.rag.chunkers import chunk_file
from app.rag.embedder import embed_texts

logger = logging.getLogger(__name__)


def index_evidence_file(
    evidence_id: str,
    db: Session,
    force_reindex: bool = False
) -> dict:
    """
    Full pipeline for one evidence file:
    1. Check if already indexed (skip unless force_reindex)
    2. Download raw bytes from MinIO
    3. Chunk according to file type
    4. Embed all chunks (batched)
    5. Upsert into Qdrant
    6. Record in evidence_chunks table

    Returns a summary dict.
    """
    # ── 1. Fetch evidence record ──────────────────────────────────────────────
    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id
    ).first()

    if not evidence:
        return {"status": "error", "message": f"Evidence {evidence_id} not found"}

    # ── 2. Check if already indexed ───────────────────────────────────────────
    existing = db.query(EvidenceChunk).filter(
        EvidenceChunk.evidence_id == evidence_id
    ).first()

    if existing and not force_reindex:
        return {
            "status": "skipped",
            "message": "Already indexed",
            "chunk_count": existing.chunk_count
        }

    # ── 3. Download from MinIO ────────────────────────────────────────────────
    try:
        response = minio_client.get_object(EVIDENCE_BUCKET, evidence.minio_path)
        raw_bytes = response.read()
        response.close()
    except Exception as e:
        _record_index_status(db, evidence, 0, "failed", str(e))
        logger.error(f"MinIO download failed for {evidence_id}: {e}")
        return {"status": "error", "message": f"MinIO download failed: {e}"}

    # ── 4. Chunk ──────────────────────────────────────────────────────────────
    try:
        raw_chunks = chunk_file(
            raw_bytes=raw_bytes,
            file_type=evidence.file_type,
            original_filename=evidence.original_filename
        )
    except Exception as e:
        _record_index_status(db, evidence, 0, "failed", str(e))
        logger.error(f"Chunking failed for {evidence_id}: {e}")
        return {"status": "error", "message": f"Chunking failed: {e}"}

    if not raw_chunks:
        _record_index_status(db, evidence, 0, "indexed", None)
        return {
            "status": "ok",
            "message": "No indexable text content",
            "chunk_count": 0
        }

    # ── 5. Embed ──────────────────────────────────────────────────────────────
    try:
        texts = [c["chunk_text"] for c in raw_chunks]
        vectors = embed_texts(texts)
    except Exception as e:
        _record_index_status(db, evidence, 0, "failed", str(e))
        logger.error(f"Embedding failed for {evidence_id}: {e}")
        return {"status": "error", "message": f"Embedding failed: {e}"}

    # ── 6. Build Qdrant payload ───────────────────────────────────────────────
    qdrant_chunks = []
    for raw_chunk, vector in zip(raw_chunks, vectors):
        qdrant_chunks.append({
            "vector": vector,
            "case_id": str(evidence.case_id),
            "evidence_id": str(evidence.id),
            "original_filename": evidence.original_filename,
            "file_type": evidence.file_type,
            **raw_chunk          # chunk_text, chunk_index, page_number, timestamp_*
        })

    # ── 7. Upsert to Qdrant ───────────────────────────────────────────────────
    try:
        qdrant_client = get_qdrant_client()
        count = upsert_chunks(qdrant_client, qdrant_chunks)
    except Exception as e:
        _record_index_status(db, evidence, 0, "failed", str(e))
        logger.error(f"Qdrant upsert failed for {evidence_id}: {e}")
        return {"status": "error", "message": f"Qdrant upsert failed: {e}"}

    # ── 8. Record in PostgreSQL ───────────────────────────────────────────────
    _record_index_status(db, evidence, count, "indexed", None)

    logger.info(f"Indexed {count} chunks for evidence {evidence_id}")
    return {
        "status": "ok",
        "evidence_id": str(evidence_id),
        "chunk_count": count,
        "file_type": evidence.file_type,
        "filename": evidence.original_filename
    }


def _record_index_status(
    db: Session,
    evidence: EvidenceFile,
    chunk_count: int,
    status: str,
    error_message: Optional[str]
):
    existing = db.query(EvidenceChunk).filter(
        EvidenceChunk.evidence_id == evidence.id
    ).first()

    if existing:
        existing.chunk_count = chunk_count
        existing.status = status
        existing.error_message = error_message
    else:
        record = EvidenceChunk(
            evidence_id=evidence.id,
            case_id=evidence.case_id,
            chunk_count=chunk_count,
            status=status,
            error_message=error_message
        )
        db.add(record)

    db.commit()