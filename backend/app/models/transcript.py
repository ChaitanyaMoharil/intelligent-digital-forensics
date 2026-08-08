from sqlalchemy import Column, String, Text, BigInteger, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
from app.db.database import Base

class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_file_id = Column(
        UUID(as_uuid=True),
        ForeignKey("evidence_files.id", ondelete="CASCADE")
    )
    full_text = Column(Text)
    language = Column(String(20))
    created_at = Column(DateTime, server_default=func.now())

class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transcript_id = Column(
        UUID(as_uuid=True),
        ForeignKey("transcripts.id", ondelete="CASCADE")
    )
    start_ms = Column(BigInteger, nullable=False)
    end_ms = Column(BigInteger, nullable=False)
    speaker_label = Column(String(50))
    text = Column(Text, nullable=False)
    qdrant_vector_id = Column(String(100), nullable=True)