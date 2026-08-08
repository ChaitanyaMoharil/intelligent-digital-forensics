"""LLaMA narrative from fused findings. [Person D] — TODO"""

from typing import List
from app.contracts.finding import Finding


def generate_narrative(case_id: str, findings: List[Finding]) -> str:
    raise NotImplementedError("reporter.narrative not implemented yet")
