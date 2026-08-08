"""Gate 1/2/3 smoke tests — run before every merge. [TODO: flesh out]"""

import pytest


@pytest.mark.skip(reason="E2E not wired yet — Gate 1: health + auth")
def test_gate1_health_and_auth():
    assert False


@pytest.mark.skip(reason="E2E not wired yet — Gate 2: evidence upload + ingestion")
def test_gate2_evidence_ingestion():
    assert False


@pytest.mark.skip(reason="E2E not wired yet — Gate 3: query → agents → findings")
def test_gate3_query_pipeline():
    assert False
