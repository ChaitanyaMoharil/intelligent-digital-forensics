# backend/tests/test_csafe.py
from app.contracts.finding import Finding
from app.validation.csafe import score_finding, filter_by_csafe, CSAFE_THRESHOLD


def test_score_finding_basic():
    strong = Finding(id="f1", case_id="c1", subtask_id="s1", agent_name="video_intelligence",
                      claim="Suspect seen at warehouse", confidence=0.75,
                      source_evidence_ids=["ev1", "ev2"], timestamp_ms=1000000)
    weak = Finding(id="f2", case_id="c1", subtask_id="s2", agent_name="coder",
                    claim="Vague match", confidence=0.4,
                    source_evidence_ids=[], timestamp_ms=None)

    assert score_finding(strong) >= CSAFE_THRESHOLD
    assert score_finding(weak) < CSAFE_THRESHOLD

    passed = filter_by_csafe([strong, weak])
    assert len(passed) == 1
    assert passed[0].id == "f1"

    print("score(strong):", score_finding(strong))
    print("score(weak):", score_finding(weak))


if __name__ == "__main__":
    test_score_finding_basic()
    print("C-SAFE test passed.")