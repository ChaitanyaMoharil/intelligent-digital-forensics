from sqlalchemy.orm import Session
from app.models.audit import AuditLog
from typing import Optional
import uuid

def log_action(
    db: Session,
    action: str,
    investigator_id,
    case_id=None,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None
):
    entry = AuditLog(
        investigator_id=investigator_id,
        case_id=case_id,
        action=action,
        details=details,
        ip_address=ip_address
    )
    db.add(entry)
    db.commit()