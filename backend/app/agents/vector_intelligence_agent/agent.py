"""Vector Intelligence Agent — semantic search over case text. [Person B — Phase 7]

Uses app.rag.retriever.fetch_context (unified: Person D Page Index + transcript Qdrant).
"""

from typing import List
import uuid

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding
from app.rag.retriever import fetch_context


class VectorIntelligenceAgent(BaseAgent):
    name = "vector"

    def run(self, subtask: Subtask) -> List[Finding]:
        chunks = fetch_context(subtask.case_id, subtask.query, top_k=8)
        findings: List[Finding] = []
        for chunk in chunks:
            evidence_id = (
                chunk.get("evidence_id")
                or chunk.get("source_evidence_id")
                or ""
            )
            source = chunk.get("source") or (chunk.get("metadata") or {}).get("source")
            findings.append(
                Finding(
                    id=str(uuid.uuid4()),
                    case_id=subtask.case_id,
                    subtask_id=subtask.id,
                    agent_name=self.name,
                    claim=chunk.get("claim")
                    or f'Text match: "{(chunk.get("text") or "")[:180]}"',
                    confidence=float(chunk.get("confidence") or chunk.get("score") or 0.0),
                    source_evidence_ids=[evidence_id] if evidence_id else [],
                    timestamp_ms=chunk.get("start_ms") or chunk.get("timestamp_ms"),
                    metadata={
                        "source": source or "rag",
                        "chunk_id": chunk.get("chunk_id"),
                        **(chunk.get("metadata") or {}),
                    },
                )
            )
        return findings
