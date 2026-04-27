from sqlalchemy import Column, String, DateTime, Integer, Float, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
import uuid
from app.db.database import Base


class QueryLog(Base):
    __tablename__ = "query_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), nullable=False)
    investigator_id = Column(UUID(as_uuid=True), nullable=True)
    query_text = Column(Text, nullable=False)
    top_k = Column(Integer, default=5)
    results_count = Column(Integer, default=0)
    results_summary = Column(JSONB, nullable=True)   # stores top result sources
    created_at = Column(DateTime, server_default=func.now())


class EvidenceChunk(Base):
    """
    Tracks which evidence files have been indexed into Qdrant.
    Prevents re-indexing the same file twice.
    """
    __tablename__ = "evidence_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_id = Column(UUID(as_uuid=True), nullable=False, unique=True)
    case_id = Column(UUID(as_uuid=True), nullable=False)
    chunk_count = Column(Integer, default=0)
    indexed_at = Column(DateTime, server_default=func.now())
    status = Column(String(50), default="indexed")   # indexed | failed
    error_message = Column(Text, nullable=True)