# backend/app/reporter/narrative.py
"""
Reporter Agent — narrative generation.
Template-based for speed/reliability (no LLM dependency risk).
Takes fused, C-SAFE-passed findings and produces report text.
"""
from typing import List
from app.contracts.finding import Finding


def generate_narrative(case_title: str, findings: List[Finding]) -> str:
    if not findings:
        return f"No findings met the C-SAFE confidence threshold for case '{case_title}'."

    lines = [f"Investigation Summary — {case_title}", ""]
    for f in findings:
        evidence_ref = ", ".join(f.source_evidence_ids) if f.source_evidence_ids else "N/A"
        lines.append(
            f"- {f.claim} (Agent: {f.agent_name}, Confidence: {round(f.confidence * 100, 1)}%, "
            f"Source Evidence: {evidence_ref})"
        )
    lines.append("")
    lines.append(f"Total findings: {len(findings)}. All findings passed C-SAFE validation (≥70%).")
    return "\n".join(lines)