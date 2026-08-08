from sqlalchemy import Column, Integer, BigInteger, String, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
import uuid
from app.db.database import Base

class Frame(Base):
    __tablename__ = "frames"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_file_id = Column(
        UUID(as_uuid=True),
        ForeignKey("evidence_files.id", ondelete="CASCADE")
    )
    frame_number = Column(Integer, nullable=False)
    timestamp_ms = Column(BigInteger, nullable=False)
    minio_path = Column(String(500), nullable=False)
    qdrant_vector_id = Column(String(100), nullable=True)