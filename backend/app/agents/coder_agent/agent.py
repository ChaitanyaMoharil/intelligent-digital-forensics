"""Coder Agent — deterministic extraction over text/CSV/WhatsApp evidence.

run() resolves the subtask's target evidence, downloads each file from
MinIO, parses it with the appropriate extractor, and turns every hit
into a Finding. No LLM is used (see PART 3 of the build spec).
"""

from __future__ import annotations

import os
import tempfile
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.agents.base_agent import BaseAgent
from app.agents.coder_agent.extractors import (
    extract_from_csv,
    extract_from_text,
    extract_from_whatsapp,
)
from app.contracts.finding import Finding
from app.contracts.subtask import Subtask
from app.core.minio_client import EVIDENCE_BUCKET, minio_client
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile

# Human-readable label per entity category, used to build claim text.
_CATEGORY_LABEL = {
    "ip_addresses": "IP address",
    "emails": "email address",
    "urls": "URL",
    "phone_numbers": "phone number",
    "dates": "date",
    "times": "time",
    "usernames": "username",
    "file_paths": "file path",
    "amounts": "monetary amount",
}

# Evidence categories the Coder Agent can meaningfully parse. EvidenceFile
# only stores a coarse file_type ("document", "video", ...), so the exact
# parser is chosen from the original filename's extension / content.
_CODER_FILE_TYPES = {"document"}


class CoderAgent(BaseAgent):
    name = "coder"

    def __init__(self, db: Optional[Session] = None):
        # A session can be injected (tests, or a shared request-scoped
        # session); otherwise the agent opens/closes its own.
        self._external_db = db is not None
        self._db = db

    # ------------------------------------------------------------------
    def run(self, subtask: Subtask) -> List[Finding]:
        db = self._db or SessionLocal()
        try:
            evidence_records = self._resolve_evidence(db, subtask)
            if not evidence_records:
                return []

            findings: List[Finding] = []
            for evidence in evidence_records:
                findings.extend(self._process_evidence(subtask, evidence))
            return findings
        finally:
            if not self._external_db:
                db.close()

    # ------------------------------------------------------------------
    def _resolve_evidence(
        self, db: Session, subtask: Subtask
    ) -> List[EvidenceFile]:
        """Fetch EvidenceFile rows for this subtask's target ids.

        Falls back to "no evidence found" (empty list) rather than raising,
        per PART 3's robustness requirement.
        """
        if not subtask.target_evidence_ids:
            return []
        try:
            records = (
                db.query(EvidenceFile)
                .filter(
                    EvidenceFile.case_id == subtask.case_id,
                    EvidenceFile.id.in_(subtask.target_evidence_ids),
                )
                .all()
            )
        except Exception:
            # Defensive: a bad id format (e.g. non-UUID) or DB hiccup should
            # not crash the pipeline — treat as "nothing found".
            return []
        return [e for e in records if e.file_type in _CODER_FILE_TYPES]

    # ------------------------------------------------------------------
    def _process_evidence(
        self, subtask: Subtask, evidence: EvidenceFile
    ) -> List[Finding]:
        text = self._download_text(evidence)
        if text is None:
            return []

        extraction = self._extract(evidence, text)
        return self._to_findings(subtask, evidence, extraction)

    # ------------------------------------------------------------------
    def _download_text(self, evidence: EvidenceFile) -> Optional[str]:
        """Download evidence bytes from MinIO and decode as text.

        Returns None (rather than raising) if the object can't be
        retrieved or decoded, so a missing/corrupt file degrades to
        "no findings" instead of crashing the whole subtask.
        """
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                local_path = os.path.join(tmpdir, "evidence_download")
                minio_client.fget_object(
                    EVIDENCE_BUCKET, evidence.minio_path, local_path
                )
                with open(local_path, "rb") as f:
                    raw = f.read()
        except Exception:
            return None

        for encoding in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        return None

    # ------------------------------------------------------------------
    def _extract(self, evidence: EvidenceFile, text: str) -> Dict[str, Any]:
        filename = (evidence.original_filename or "").lower()

        if filename.endswith(".csv"):
            return extract_from_csv(text)

        if self._looks_like_whatsapp(text):
            return extract_from_whatsapp(text)

        return extract_from_text(text)

    @staticmethod
    def _looks_like_whatsapp(text: str) -> bool:
        """Sniff for WhatsApp export formatting rather than trusting the
        filename, since exports are usually named chat.txt/_chat.txt."""
        from app.agents.coder_agent.extractors import _WHATSAPP_LINE_RE

        lines = [l for l in text.splitlines() if l.strip()][:25]
        if not lines:
            return False
        hits = sum(1 for l in lines if _WHATSAPP_LINE_RE.match(l.strip()))
        return hits >= max(2, len(lines) // 4)

    # ------------------------------------------------------------------
    def _to_findings(
        self,
        subtask: Subtask,
        evidence: EvidenceFile,
        extraction: Dict[str, List[Dict[str, Any]]],
    ) -> List[Finding]:
        findings: List[Finding] = []
        for category, hits in extraction.items():
            label = _CATEGORY_LABEL.get(category, category)
            for hit in hits:
                value = hit.get("value")
                context = hit.get("context", "")
                if not value:
                    continue
                claim = (
                    f"Found {label} '{value}' in "
                    f"'{evidence.original_filename}'"
                    + (f" (context: \"{context}\")" if context else "")
                )
                findings.append(
                    Finding(
                        id=str(uuid.uuid4()),
                        case_id=subtask.case_id,
                        subtask_id=subtask.id,
                        agent_name=self.name,
                        claim=claim,
                        confidence=0.9,  # deterministic regex match, no ambiguity
                        source_evidence_ids=[str(evidence.id)],
                        timestamp_ms=None,
                        metadata={
                            "category": category,
                            "value": value,
                            "context": context,
                            "evidence_filename": evidence.original_filename,
                        },
                    )
                )
        return findings
