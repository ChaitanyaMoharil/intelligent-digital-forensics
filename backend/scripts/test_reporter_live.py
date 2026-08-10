# backend/scripts/test_reporter_live.py
import sys
sys.path.insert(0, '/app')
from app.contracts.finding import Finding
from app.validation.csafe import filter_by_csafe
from app.reporter.narrative import generate_narrative
from app.reporter.pdf_builder import build_pdf_report

CASE_TITLE = "Theft at ABC Electronics Store"

# realistic findings — swap for real agent output once B/C ship
raw_findings = [
    Finding(id="f1", case_id="c1", subtask_id="s1", agent_name="coder",
            claim="Alarm triggered at 01:53 AM following door forced open at 01:45 AM",
            confidence=0.85, source_evidence_ids=["entry_log_csv_id"], timestamp_ms=1000000),
    Finding(id="f2", case_id="c1", subtask_id="s2", agent_name="vector_intelligence",
            claim="Incident report confirms two laptops and cash missing from storage room",
            confidence=0.8, source_evidence_ids=["incident_report_pdf_id"], timestamp_ms=1000500),
    Finding(id="f3", case_id="c1", subtask_id="s3", agent_name="coder",
            claim="Weak, low-confidence match unrelated to case",
            confidence=0.3, source_evidence_ids=[], timestamp_ms=None),
]

passed = filter_by_csafe(raw_findings)
narrative = generate_narrative(CASE_TITLE, passed)
path = build_pdf_report("/app/scripts/output_report.pdf", CASE_TITLE, narrative, passed)

print(f"Findings passed C-SAFE: {len(passed)} / {len(raw_findings)}")
print(narrative)
print(f"PDF written to: {path}")