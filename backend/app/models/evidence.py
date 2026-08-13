from sqlalchemy import Column, String, DateTime, BigInteger, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
from app.db.database import Base

class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"))
    original_filename = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=False)
    minio_path = Column(String(500), nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    file_size_bytes = Column(BigInteger)
    processing_status = Column(String(50), default="pending")
    ingested_at = Column(DateTime, server_default=func.now())
    extracted_text = Column(Text, nullable=True)
    # suspect = probe photo; scene = CCTV/still to search; auto = infer from filename
    evidence_role = Column(String(20), nullable=True, default="auto")
