# backend/tests/test_fusion.py
from app.contracts.finding import Finding
from app.fusion.correlator import correlate


def test_correlate_groups_by_time_and_separates_unrelated():
    findings = [
        Finding(id="f1", case_id="c1", subtask_id="s1", agent_name="video_intelligence",
                claim="Suspect seen entering warehouse", confidence=0.85,
                source_evidence_ids=["ev-video-1"], timestamp_ms=1000000),
        Finding(id="f2", case_id="c1", subtask_id="s2", agent_name="coder",
                claim="Alarm triggered at warehouse", confidence=0.9,
                source_evidence_ids=["ev-log-1"], timestamp_ms=1002000),
        Finding(id="f3", case_id="c1", subtask_id="s3", agent_name="vector_intelligence",
                claim="Unrelated financial note from a different day", confidence=0.6,
                source_evidence_ids=["ev-doc-1"], timestamp_ms=99999999),
    ]

    clusters = correlate(findings)

    assert len(clusters) == 2
    assert set(clusters[0]["agents_involved"]) == {"video_intelligence", "coder"}
    assert clusters[1]["agents_involved"] == ["vector_intelligence"]
    print("Fusion test passed:", clusters)


if __name__ == "__main__":
    test_correlate_groups_by_time_and_separates_unrelated()