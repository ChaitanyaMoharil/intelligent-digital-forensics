"""Tests for the Biometric Agent.

Pure-math tests (cosine similarity, contract validation) run with no
external dependencies. Model-integration tests that would need a real
InsightFace/ONNX model load are mocked so the suite stays fast and
doesn't require a live Postgres/MinIO/GPU. See PART 6 of the build spec.
"""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.agents.biometric_agent.face_match import (
    DEFAULT_MATCH_THRESHOLD,
    cosine_similarity,
    match_faces,
)
from app.agents.biometric_agent.agent import BiometricAgent, _similarity_to_confidence
from app.contracts.finding import Finding
from app.contracts.subtask import Subtask


# ── pure math tests (no model loading) ──


def test_cosine_similarity_identical_embeddings_is_high():
    rng = np.random.default_rng(42)
    vec = rng.normal(size=512).astype(np.float32)
    sim = cosine_similarity(vec, vec)
    assert sim == pytest.approx(1.0, abs=1e-5)


def test_cosine_similarity_different_embeddings_is_lower():
    rng = np.random.default_rng(0)
    a = rng.normal(size=512).astype(np.float32)
    b = rng.normal(size=512).astype(np.float32)
    sim_same = cosine_similarity(a, a)
    sim_diff = cosine_similarity(a, b)
    assert sim_diff < sim_same
    # Two random high-dim vectors should be close to orthogonal.
    assert abs(sim_diff) < 0.3


def test_cosine_similarity_opposite_vectors_is_negative():
    a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    b = np.array([-1.0, 0.0, 0.0], dtype=np.float32)
    assert cosine_similarity(a, b) == pytest.approx(-1.0)


def test_cosine_similarity_handles_zero_vector():
    a = np.zeros(512, dtype=np.float32)
    b = np.ones(512, dtype=np.float32)
    assert cosine_similarity(a, b) == 0.0


def test_match_faces_sorts_and_flags_threshold():
    probe = np.array([1.0, 0.0], dtype=np.float32)
    gallery = [
        {"embedding": np.array([1.0, 0.0], dtype=np.float32), "id": "high"},
        {"embedding": np.array([0.0, 1.0], dtype=np.float32), "id": "low"},
    ]
    results = match_faces(probe, gallery, threshold=0.5)
    assert results[0]["id"] == "high"
    assert results[0]["is_match"] is True
    assert results[1]["id"] == "low"
    assert results[1]["is_match"] is False
    # Extra keys (id) pass through untouched.
    assert "id" in results[0]


def test_similarity_to_confidence_is_not_the_raw_similarity():
    conf_at_threshold = _similarity_to_confidence(DEFAULT_MATCH_THRESHOLD, DEFAULT_MATCH_THRESHOLD)
    assert conf_at_threshold == pytest.approx(0.5)
    conf_high = _similarity_to_confidence(0.9, DEFAULT_MATCH_THRESHOLD)
    assert conf_high == 1.0
    conf_low = _similarity_to_confidence(-0.5, DEFAULT_MATCH_THRESHOLD)
    assert conf_low == 0.0


# ── Finding contract validation for biometric output ──


def test_biometric_finding_matches_contract():
    f = Finding(
        id="f1",
        case_id="case-1",
        subtask_id="sub-1",
        agent_name="biometric",
        claim="Detected face matches reference image",
        confidence=0.82,
        source_evidence_ids=["ev-target"],
        timestamp_ms=15000,
        metadata={
            "similarity": 0.61,
            "match": True,
            "bbox": [10.0, 20.0, 100.0, 120.0],
            "reference_image_id": "ev-ref",
            "target_evidence_id": "ev-target",
        },
    )
    assert f.agent_name == "biometric"
    assert 0.0 <= f.confidence <= 1.0
    assert f.metadata["similarity"] != f.confidence  # similarity != confidence, by design


# ── BiometricAgent.run() integration (DB + MinIO + detector mocked) ──


def _make_subtask(reference_image_id, target_evidence_ids):
    return Subtask(
        id="sub-1",
        case_id="case-1",
        query="Does this suspect appear in the evidence?",
        target_agent="biometric",
        reference_image_id=reference_image_id,
        target_evidence_ids=target_evidence_ids,
    )


def _mock_evidence(id_, case_id="case-1", file_type="image", filename="photo.jpg"):
    ev = MagicMock()
    ev.id = id_
    ev.case_id = case_id
    ev.file_type = file_type
    ev.original_filename = filename
    ev.minio_path = f"cases/{case_id}/image/{id_}.jpg"
    return ev


def test_biometric_agent_returns_empty_when_missing_reference_or_targets():
    agent = BiometricAgent(db=MagicMock())
    assert agent.run(_make_subtask(None, ["ev-1"])) == []
    assert agent.run(_make_subtask("ev-ref", [])) == []


def test_biometric_agent_produces_findings_for_detected_faces():
    ref_evidence = _mock_evidence("ev-ref", filename="suspect.jpg")
    target_evidence = _mock_evidence("ev-target", filename="cctv_still.jpg")

    # Patch the agent's internal resolver methods directly rather than
    # emulating the full SQLAlchemy fluent query interface.
    agent = BiometricAgent(db=MagicMock())
    agent._get_evidence_file = MagicMock(
        side_effect=lambda db, case_id, ev_id, file_types=None: {
            "ev-ref": ref_evidence,
            "ev-target": target_evidence,
        }.get(ev_id)
    )
    agent._get_frame = MagicMock(return_value=None)

    ref_embedding = np.array([1.0, 0.0], dtype=np.float32)
    target_face_same = {
        "bbox": [0.0, 0.0, 50.0, 50.0],
        "det_score": 0.99,
        "embedding": np.array([1.0, 0.0], dtype=np.float32),
    }

    def fake_download(source):
        return "/tmp/fake_path.jpg"

    agent._download_from_source = MagicMock(side_effect=fake_download)
    agent._cleanup = MagicMock()

    with patch(
        "app.agents.biometric_agent.agent.detect_faces",
        side_effect=[[{"bbox": [0, 0, 10, 10], "det_score": 0.9, "embedding": ref_embedding}], [target_face_same]],
    ):
        subtask = _make_subtask("ev-ref", ["ev-target"])
        findings = agent.run(subtask)

    assert len(findings) == 1
    finding = findings[0]
    assert isinstance(finding, Finding)
    assert finding.agent_name == "biometric"
    assert finding.metadata["match"] is True
    assert finding.metadata["similarity"] == pytest.approx(1.0)
    assert "ev-target" in finding.source_evidence_ids


def test_biometric_agent_no_faces_returns_empty_list():
    ref_evidence = _mock_evidence("ev-ref", filename="suspect.jpg")
    target_evidence = _mock_evidence("ev-target", filename="empty_room.jpg")

    agent = BiometricAgent(db=MagicMock())
    agent._get_evidence_file = MagicMock(
        side_effect=lambda db, case_id, ev_id, file_types=None: {
            "ev-ref": ref_evidence,
            "ev-target": target_evidence,
        }.get(ev_id)
    )
    agent._get_frame = MagicMock(return_value=None)
    agent._download_from_source = MagicMock(return_value="/tmp/fake_path.jpg")
    agent._cleanup = MagicMock()

    ref_embedding = np.array([1.0, 0.0], dtype=np.float32)
    with patch(
        "app.agents.biometric_agent.agent.detect_faces",
        side_effect=[[{"bbox": [0, 0, 10, 10], "det_score": 0.9, "embedding": ref_embedding}], []],
    ):
        subtask = _make_subtask("ev-ref", ["ev-target"])
        findings = agent.run(subtask)

    assert findings == []
