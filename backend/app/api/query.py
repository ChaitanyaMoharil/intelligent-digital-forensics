"""Query API — Chat Manager → TTA → Router."""

from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator
from app.models.case import Case

from app.pipeline.orchestrator import run_query


router = APIRouter(
    prefix="/cases/{case_id}/query",
    tags=["Query"],
)


class QueryIn(BaseModel):
    query: str


class QueryOut(BaseModel):
    status: str
    message: str
    query_id: Optional[str] = None
    result: Optional[dict] = None


@router.post(
    "/",
    response_model=QueryOut,
)
async def submit_query(
    case_id: str,
    body: QueryIn,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(
        get_current_investigator
    ),
):

    case = (
        db.query(Case)
        .filter(
            Case.id == case_id,
            Case.investigator_id
            == current_investigator.id,
        )
        .first()
    )

    if not case:
        raise HTTPException(
            status_code=404,
            detail="Case not found",
        )

    if not body.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty",
        )

    try:

        result = await run_query(
            case_id=str(case_id),
            query=body.query.strip(),
            investigator_id=str(current_investigator.id),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    return QueryOut(
        status="completed",
        message="Query processed successfully",
        query_id=result["query_id"],
        result=result,
    )