"""Join List[Finding] across agents on case_id + time window. [Person D] — TODO"""

from typing import List
from app.contracts.finding import Finding


def correlate(findings: List[Finding], window_ms: int = 60_000) -> List[Finding]:
    raise NotImplementedError("fusion.correlator not implemented yet")
