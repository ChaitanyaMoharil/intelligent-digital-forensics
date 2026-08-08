"""C-SAFE Lite confidence formula (§4.2.3). [Person D] — TODO

Threshold note: C-SAFE gate typically 0.70 — configure in settings when implemented.
"""

from typing import List
from app.contracts.finding import Finding

CSAFE_THRESHOLD = 0.70


def score_finding(finding: Finding) -> float:
    raise NotImplementedError("validation.csafe not implemented yet")


def filter_by_csafe(findings: List[Finding], threshold: float = CSAFE_THRESHOLD) -> List[Finding]:
    raise NotImplementedError("validation.csafe not implemented yet")
