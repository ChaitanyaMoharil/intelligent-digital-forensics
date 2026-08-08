from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import hashlib
import uuid
import os
from fastapi import Request

from app.ingestion.celery_tasks import process_video, process_audio
from app.db.database import get_db
from app.models.evidence import EvidenceFile
from app.models.case import Case
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator
from app.core.minio_client import upload_file_to_minio, get_file_url
from app.core.audit import log_action
from app.rag.text_extract import extract_text_from_bytes

router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["Evidence"])

# ── Allowed file types ──
ALLOWED_TYPES = {
    # Video
    "video/mp4": "video",
    "video/x-msvideo": "video",
    "video/quicktime": "video",
    "video/x-matroska": "video",
    # Audio
    "audio/mpeg": "audio",
    "audio/wav": "audio",
    "audio/x-wav": "audio",
    "audio/mp4": "audio",
    "audio/aac": "audio",
    # Image
    "image/jpeg": "image",
    "image/png": "image",
    "image/bmp": "image",
    # Document
    "application/pdf": "document",
    "text/plain": "document",
    "text/csv": "document",
}

# ── Schemas ──
class EvidenceOut(BaseModel):
    id: str
    case_id: str
    original_filename: str
    file_type: str
    minio_path: str
    sha256_hash: str
    file_size_bytes: int
    ingested_at: datetime

class EvidenceWithUrl(EvidenceOut):
    download_url: Optional[str] = None

# ── Helper ──
def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == investigator_id
    ).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case

# ── Routes ──
@router.post(
    "/",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED
)
async def upload_evidence(
    case_id: str,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    # Verify case belongs to investigator
    get_case_or_404(case_id, current_investigator.id, db)

    # Check file type
    content_type = file.content_type or "application/octet-stream"
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{content_type}' not allowed. Supported: video, audio, image, pdf, text, csv"
        )

    # Read file and compute SHA-256
    file_data = await file.read()
    sha256 = hashlib.sha256(file_data).hexdigest()
    file_size = len(file_data)
    extracted = extract_text_from_bytes(file_data, ALLOWED_TYPES[content_type], file.filename)

    # Check for duplicate (same hash in same case)
    existing = db.query(EvidenceFile).filter(
        EvidenceFile.case_id == case_id,
        EvidenceFile.sha256_hash == sha256
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"This file already exists in the case (hash match). Evidence ID: {existing.id}"
        )

    # Build MinIO path
    file_ext = os.path.splitext(file.filename)[1].lower()
    file_type = ALLOWED_TYPES[content_type]
    minio_path = f"cases/{case_id}/{file_type}/{uuid.uuid4()}{file_ext}"

    # Upload to MinIO
    upload_file_to_minio(file_data, minio_path, content_type)

    # Save to PostgreSQL
    evidence = EvidenceFile(
        case_id=case_id,
        original_filename=file.filename,
        file_type=file_type,
        minio_path=minio_path,
        sha256_hash=sha256,
        file_size_bytes=file_size,
        extracted_text=extracted,
    )
    db.add(evidence)
    db.commit()
    # Trigger background processing based on file type
    if file_type == "video":
        process_video.delay(str(evidence.id))
    elif file_type == "audio":
        process_audio.delay(str(evidence.id))
    db.refresh(evidence)
    log_action(
        db=db,
        action="EVIDENCE_UPLOADED",
        investigator_id=current_investigator.id,
        case_id=case_id,
        details={
            "filename": file.filename,
            "file_type": file_type,
            "sha256": sha256,
            "size_bytes": file_size
        },
        ip_address=request.client.host
    )
    return EvidenceOut(
        id=str(evidence.id),
        case_id=str(evidence.case_id),
        original_filename=evidence.original_filename,
        file_type=evidence.file_type,
        minio_path=evidence.minio_path,
        sha256_hash=evidence.sha256_hash,
        file_size_bytes=evidence.file_size_bytes,
        ingested_at=evidence.ingested_at
    )

@router.get("/", response_model=List[EvidenceOut])
def list_evidence(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    get_case_or_404(case_id, current_investigator.id, db)

    files = db.query(EvidenceFile).filter(
        EvidenceFile.case_id == case_id
    ).order_by(EvidenceFile.ingested_at.desc()).all()

    return [
        EvidenceOut(
            id=str(f.id),
            case_id=str(f.case_id),
            original_filename=f.original_filename,
            file_type=f.file_type,
            minio_path=f.minio_path,
            sha256_hash=f.sha256_hash,
            file_size_bytes=f.file_size_bytes,
            ingested_at=f.ingested_at
        ) for f in files
    ]

@router.get("/{evidence_id}", response_model=EvidenceWithUrl)
def get_evidence(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    get_case_or_404(case_id, current_investigator.id, db)

    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id
    ).first()

    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    download_url = get_file_url(evidence.minio_path)

    return EvidenceWithUrl(
        id=str(evidence.id),
        case_id=str(evidence.case_id),
        original_filename=evidence.original_filename,
        file_type=evidence.file_type,
        minio_path=evidence.minio_path,
        sha256_hash=evidence.sha256_hash,
        file_size_bytes=evidence.file_size_bytes,
        ingested_at=evidence.ingested_at,
        download_url=download_url
    )

@router.delete("/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(
    case_id: str,
    evidence_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    get_case_or_404(case_id, current_investigator.id, db)

    evidence = db.query(EvidenceFile).filter(
        EvidenceFile.id == evidence_id,
        EvidenceFile.case_id == case_id
    ).first()

    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence not found")

    db.delete(evidence)
    db.commit()