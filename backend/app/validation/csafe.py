# backend/app/validation/csafe.py
"""
C-SAFE Lite confidence formula (§4.2.3).

Scores a single Finding using signals available at scoring time:
- confidence: the agent's own self-reported confidence (already on Finding)
- source_evidence_ids: more corroborating evidence = stronger finding
- timestamp_ms present: findings anchored in time are more verifiable

This runs live, on real findings, for any case, any query — no ground
truth required for normal operation. ground_truth files (test_corpus/)
are used ONLY to validate that this formula behaves correctly, as a
one-time proof for the report, following AutoDFBench's (Wickramasekara
et al., 2025, DFDS) precision/recall/F1 methodology.
"""
from typing import List
from app.contracts.finding import Finding

CSAFE_THRESHOLD = 0.70


def score_finding(finding: Finding) -> float:
    base = finding.confidence  # agent's own self-reported confidence, 0.0-1.0

    # Soundness boost: findings backed by multiple evidence sources are more trustworthy
    corroboration = min(len(finding.source_evidence_ids) * 0.1, 0.2)

    # Explainability boost: a finding traceable to real evidence beats one that isn't
    explainability = 0.1 if finding.source_evidence_ids else 0.0

    # Fidelity check: findings anchored to a real timestamp are more verifiable/auditable
    fidelity = 0.05 if finding.timestamp_ms is not None else 0.0

    score = min(base + corroboration + explainability + fidelity, 1.0)
    return round(score, 3)


def filter_by_csafe(findings: List[Finding], threshold: float = CSAFE_THRESHOLD) -> List[Finding]:
    return [f for f in findings if score_finding(f) >= threshold]