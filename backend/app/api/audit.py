from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from app.db.database import get_db
from app.models.audit import AuditLog
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator

router = APIRouter(prefix="/audit", tags=["Audit Log"])

class AuditOut(BaseModel):
    id: str
    investigator_id: str
    case_id: Optional[str]
    action: str
    details: Optional[dict]
    ip_address: Optional[str]
    created_at: datetime

@router.get("/", response_model=List[AuditOut])
def get_audit_log(
    case_id: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    query = db.query(AuditLog).filter(
        AuditLog.investigator_id == current_investigator.id
    )
    if case_id:
        query = query.filter(AuditLog.case_id == case_id)

    logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()

    return [
        AuditOut(
            id=str(l.id),
            investigator_id=str(l.investigator_id),
            case_id=str(l.case_id) if l.case_id else None,
            action=l.action,
            details=l.details,
            ip_address=l.ip_address,
            created_at=l.created_at
        ) for l in logs
    ]