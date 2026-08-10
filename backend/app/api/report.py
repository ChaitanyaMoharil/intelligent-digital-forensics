# backend/app/api/report.py
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from app.contracts.finding import Finding
from app.validation.csafe import filter_by_csafe
from app.reporter.narrative import generate_narrative
from app.reporter.pdf_builder import build_pdf_report

router = APIRouter(prefix="/cases/{case_id}", tags=["Report"])

@router.post("/generate-report")
def generate_report(case_id: str, case_title: str, findings: list[Finding]):
    passed = filter_by_csafe(findings)
    narrative = generate_narrative(case_title, passed)
    path = f"/app/reports/{case_id}_report.pdf"
    build_pdf_report(path, case_title, narrative, passed)
    return FileResponse(path, filename=f"{case_id}_report.pdf", media_type="application/pdf")