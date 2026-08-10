"""Tests for the Coder Agent (extractors + CoderAgent.run()).

DB and MinIO are mocked throughout — no live Postgres/MinIO required.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.agents.coder_agent.extractors import (
    extract_from_csv,
    extract_from_text,
    extract_from_whatsapp,
)
from app.agents.coder_agent.agent import CoderAgent
from app.contracts.finding import Finding
from app.contracts.subtask import Subtask


# ── extractor unit tests (pure functions, no mocking needed) ──


def test_ip_extraction():
    text = "Connection from 192.168.1.10 and 10.0.0.1, also 999.999.999.999 (invalid)."
    result = extract_from_text(text)
    values = {h["value"] for h in result["ip_addresses"]}
    assert "192.168.1.10" in values
    assert "10.0.0.1" in values
    assert "999.999.999.999" not in values


def test_email_extraction():
    text = "Contact suspect at john.doe+work@example.co.uk for details."
    result = extract_from_text(text)
    values = {h["value"] for h in result["emails"]}
    assert "john.doe+work@example.co.uk" in values


def test_url_extraction():
    text = "Visited https://malicious-site.example/path?x=1 and www.other.com today."
    result = extract_from_text(text)
    values = {h["value"] for h in result["urls"]}
    assert any(v.startswith("https://malicious-site.example") for v in values)
    assert any(v.startswith("www.other.com") for v in values)


def test_amount_extraction():
    text = "Paid $1,250.50 to the account, later 500 USD and Rs. 2000 more."
    result = extract_from_text(text)
    values = {h["value"] for h in result["amounts"]}
    assert "$1,250.50" in values
    assert any("USD" in v for v in values)
    assert any("Rs" in v or "rs" in v.lower() for v in values)


def test_extract_from_text_handles_empty_input():
    result = extract_from_text("")
    assert all(result[cat] == [] for cat in result)


def test_csv_extraction_flattens_rows():
    csv_text = "name,email,ip\nJohn,john@example.com,192.168.0.5\nJane,jane@example.com,10.1.1.1\n"
    result = extract_from_csv(csv_text)
    emails = {h["value"] for h in result["emails"]}
    ips = {h["value"] for h in result["ip_addresses"]}
    assert "john@example.com" in emails and "jane@example.com" in emails
    assert "192.168.0.5" in ips and "10.1.1.1" in ips


def test_whatsapp_extraction_pulls_sender_as_username():
    chat = (
        "12/08/23, 10:15 AM - John Doe: Hey, send it to 192.168.1.5\n"
        "12/08/23, 10:16 AM - Priya Singh: sure, will do\n"
    )
    result = extract_from_whatsapp(chat)
    usernames = {h["value"] for h in result["usernames"]}
    assert "John Doe" in usernames
    assert "Priya Singh" in usernames


# ── CoderAgent.run() tests (DB + MinIO mocked) ──


def _make_subtask(target_ids):
    return Subtask(
        id="sub-1",
        case_id="case-1",
        query="Find identifiers in the log",
        target_agent="coder",
        target_evidence_ids=target_ids,
    )


def test_coder_agent_no_evidence_returns_empty_list():
    agent = CoderAgent(db=MagicMock())
    subtask = _make_subtask([])
    findings = agent.run(subtask)
    assert findings == []


def test_coder_agent_generates_valid_findings():
    mock_evidence = MagicMock()
    mock_evidence.id = "ev-1"
    mock_evidence.case_id = "case-1"
    mock_evidence.original_filename = "access.log"
    mock_evidence.file_type = "document"
    mock_evidence.minio_path = "cases/case-1/document/access.log"

    mock_db = MagicMock()
    mock_query = mock_db.query.return_value
    mock_query.filter.return_value.all.return_value = [mock_evidence]

    agent = CoderAgent(db=mock_db)
    subtask = _make_subtask(["ev-1"])

    file_contents = b"User login from 192.168.1.10 at 09:30, contact admin@example.com"

    def fake_fget_object(bucket, path, local_path):
        with open(local_path, "wb") as f:
            f.write(file_contents)

    with patch(
        "app.agents.coder_agent.agent.minio_client.fget_object",
        side_effect=fake_fget_object,
    ):
        findings = agent.run(subtask)

    assert len(findings) > 0
    for f in findings:
        assert isinstance(f, Finding)
        assert f.agent_name == "coder"
        assert f.case_id == "case-1"
        assert f.subtask_id == "sub-1"
        assert "ev-1" in f.source_evidence_ids
        assert 0.0 <= f.confidence <= 1.0

    categories = {f.metadata["category"] for f in findings}
    assert "ip_addresses" in categories
    assert "emails" in categories


def test_coder_agent_missing_file_returns_empty_not_crash():
    mock_evidence = MagicMock()
    mock_evidence.id = "ev-2"
    mock_evidence.case_id = "case-1"
    mock_evidence.original_filename = "missing.log"
    mock_evidence.file_type = "document"
    mock_evidence.minio_path = "cases/case-1/document/missing.log"

    mock_db = MagicMock()
    mock_query = mock_db.query.return_value
    mock_query.filter.return_value.all.return_value = [mock_evidence]

    agent = CoderAgent(db=mock_db)
    subtask = _make_subtask(["ev-2"])

    with patch(
        "app.agents.coder_agent.agent.minio_client.fget_object",
        side_effect=Exception("object not found"),
    ):
        findings = agent.run(subtask)

    assert findings == []
