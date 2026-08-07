"""POST /cases/{id}/query — Chat Manager → TTA → Router. [Person A] — TODO"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator

router = APIRouter(prefix="/cases/{case_id}/query", tags=["Query"])


class QueryIn(BaseModel):
    query: str


class QueryOut(BaseModel):
    status: str
    message: str
    query_id: Optional[str] = None


@router.post("/", response_model=QueryOut, status_code=status.HTTP_202_ACCEPTED)
def submit_query(
    case_id: str,
    body: QueryIn,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    # TODO: kick off Chat Manager → TTA → Router pipeline
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Query pipeline not implemented yet",
    )
