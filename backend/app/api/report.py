# backend/app/api/report.py
"""POST /cases/{id}/generate-report — C-SAFE filter + narrative PDF. [Person D]"""

import os
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.auth import get_current_investigator
from app.models.investigator import Investigator
from app.models.case import Case
from app.contracts.finding import Finding
from app.validation.csafe import filter_by_csafe, CSAFE_THRESHOLD
from app.reporter.narrative import generate_narrative
from app.reporter.pdf_builder import build_pdf_report

router = APIRouter(prefix="/cases/{case_id}", tags=["Report"])

REPORTS_DIR = os.environ.get("REPORTS_DIR", "/app/reports")


class ReportRequest(BaseModel):
    case_title: str = Field(..., min_length=1, max_length=300)
    findings: List[Finding] = Field(default_factory=list)


class ReportMeta(BaseModel):
    findings_submitted: int
    findings_passed_csafe: int
    csafe_threshold: float
    narrative: str


def get_case_or_404(case_id: str, investigator_id, db: Session) -> Case:
    case = (
        db.query(Case)
        .filter(Case.id == case_id, Case.investigator_id == investigator_id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.post("/generate-report")
def generate_report(
    case_id: str,
    body: ReportRequest,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    get_case_or_404(case_id, current_investigator.id, db)

    passed = filter_by_csafe(body.findings)
    narrative = generate_narrative(body.case_title, passed)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    path = os.path.join(REPORTS_DIR, f"{case_id}_report.pdf")
    build_pdf_report(path, body.case_title, narrative, passed)

    return FileResponse(
        path,
        filename=f"{case_id}_report.pdf",
        media_type="application/pdf",
        headers={
            "X-Findings-Submitted": str(len(body.findings)),
            "X-Findings-Passed-CSAFE": str(len(passed)),
            "X-CSAFE-Threshold": str(CSAFE_THRESHOLD),
        },
    )


@router.post("/report-preview", response_model=ReportMeta)
def report_preview(
    case_id: str,
    body: ReportRequest,
    db: Session = Depends(get_db),
    current_investigator: Investigator = Depends(get_current_investigator),
):
    """Preview C-SAFE filtering + narrative without downloading PDF."""
    get_case_or_404(case_id, current_investigator.id, db)
    passed = filter_by_csafe(body.findings)
    narrative = generate_narrative(body.case_title, passed)
    return ReportMeta(
        findings_submitted=len(body.findings),
        findings_passed_csafe=len(passed),
        csafe_threshold=CSAFE_THRESHOLD,
        narrative=narrative,
    )
