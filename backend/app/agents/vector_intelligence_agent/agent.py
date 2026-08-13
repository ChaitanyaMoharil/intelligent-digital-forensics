"""Vector Intelligence Agent — semantic search over case text. [Person B — Phase 7]

Runs unified Page Index + transcript search on Celery (MiniLM lives there).
"""

from typing import List
import uuid

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding
from app.core.task_dispatch import run_text_search


class VectorIntelligenceAgent(BaseAgent):
    name = "vector"

    def run(self, subtask: Subtask) -> List[Finding]:
        payload = run_text_search(subtask.case_id, subtask.query, top_k=8)
        hits = payload.get("results") or []
        findings: List[Finding] = []
        for hit in hits:
            evidence_id = hit.get("evidence_id") or hit.get("source_evidence_id") or ""
            source = hit.get("source") or (hit.get("metadata") or {}).get("source")
            findings.append(
                Finding(
                    id=str(uuid.uuid4()),
                    case_id=subtask.case_id,
                    subtask_id=subtask.id,
                    agent_name=self.name,
                    claim=hit.get("claim")
                    or f'Text match: "{(hit.get("text") or "")[:180]}"',
                    confidence=float(hit.get("confidence") or hit.get("score") or 0.0),
                    source_evidence_ids=[evidence_id] if evidence_id else [],
                    timestamp_ms=hit.get("start_ms") or hit.get("timestamp_ms"),
                    metadata={
                        "source": source or "rag",
                        "chunk_id": hit.get("chunk_id"),
                        **(hit.get("metadata") or {}),
                    },
                )
            )
        return findings
