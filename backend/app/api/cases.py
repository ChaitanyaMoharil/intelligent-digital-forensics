from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
import uuid
from fastapi import Request

from app.db.database import get_db
from app.models.case import Case
from app.models.investigator import Investigator
from app.api.auth import get_current_investigator
from app.core.audit import log_action

router = APIRouter(prefix="/cases", tags=["Cases"])

# ── Schemas ──
class CaseCreate(BaseModel):
    title: str
    description: Optional[str] = None
    suspect_name: Optional[str] = None

class CaseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    suspect_name: Optional[str] = None
    status: Optional[str] = None

class CaseOut(BaseModel):
    id: str
    case_number: str
    title: str
    description: Optional[str]
    status: str
    suspect_name: Optional[str]
    investigator_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# ── Helper ──
def generate_case_number() -> str:
    prefix = "IDF"
    timestamp = datetime.utcnow().strftime("%Y%m%d")
    unique = str(uuid.uuid4())[:6].upper()
    return f"{prefix}-{timestamp}-{unique}"

# ── Routes ──
@router.post("/", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    case = Case(
        case_number=generate_case_number(),
        title=payload.title,
        description=payload.description,
        suspect_name=payload.suspect_name,
        investigator_id=current_investigator.id,
        status="open"
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    log_action(
        db=db,
        action="CASE_CREATED",
        investigator_id=current_investigator.id,
        case_id=case.id,
        details={"case_number": case.case_number, "title": case.title},
        ip_address=request.client.host
    )

    return CaseOut(
        id=str(case.id),
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
        suspect_name=case.suspect_name,
        investigator_id=str(case.investigator_id),
        created_at=case.created_at,
        updated_at=case.updated_at
    )

@router.get("/", response_model=List[CaseOut])
def list_cases(
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    cases = db.query(Case).filter(
        Case.investigator_id == current_investigator.id
    ).order_by(Case.created_at.desc()).all()

    return [
        CaseOut(
            id=str(c.id),
            case_number=c.case_number,
            title=c.title,
            description=c.description,
            status=c.status,
            suspect_name=c.suspect_name,
            investigator_id=str(c.investigator_id),
            created_at=c.created_at,
            updated_at=c.updated_at
        ) for c in cases
    ]

@router.get("/{case_id}", response_model=CaseOut)
def get_case(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    return CaseOut(
        id=str(case.id),
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
        suspect_name=case.suspect_name,
        investigator_id=str(current_investigator.id),
        created_at=case.created_at,
        updated_at=case.updated_at
    )

@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: str,
    payload: CaseUpdate,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    valid_statuses = ["open", "closed", "pending", "archived"]
    if payload.status and payload.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {valid_statuses}"
        )

    if payload.title is not None:
        case.title = payload.title
    if payload.description is not None:
        case.description = payload.description
    if payload.suspect_name is not None:
        case.suspect_name = payload.suspect_name
    if payload.status is not None:
        case.status = payload.status

    db.commit()
    db.refresh(case)

    return CaseOut(
        id=str(case.id),
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        status=case.status,
        suspect_name=case.suspect_name,
        investigator_id=str(case.investigator_id),
        created_at=case.created_at,
        updated_at=case.updated_at
    )

@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case_id: str,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator)
):
    case = db.query(Case).filter(
        Case.id == case_id,
        Case.investigator_id == current_investigator.id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    db.delete(case)
    db.commit()