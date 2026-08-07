"""ReportLab PDF builder — cites source_evidence_id per finding. [Person D] — TODO"""

from typing import List
from app.contracts.finding import Finding


def build_pdf(case_id: str, narrative: str, findings: List[Finding], out_path: str) -> str:
    raise NotImplementedError("reporter.pdf_builder not implemented yet")
