"""Validate agent outputs against contracts.finding.Finding."""

import pytest
from app.contracts.finding import Finding


def test_finding_contract_minimal():
    f = Finding(
        id="f1",
        case_id="c1",
        subtask_id="s1",
        agent_name="vector",
        claim="Sample claim",
        confidence=0.8,
        source_evidence_ids=["e1"],
    )
    assert f.confidence == 0.8


def test_finding_rejects_bad_confidence():
    with pytest.raises(Exception):
        Finding(
            id="f1",
            case_id="c1",
            subtask_id="s1",
            agent_name="vector",
            claim="bad",
            confidence=1.5,
        )
