"""Video Intelligence Agent — CLIP search over indexed frames. [Person B]

Runs search on the Celery worker (torch/CLIP live there), not in FastAPI.
"""

from typing import List
import uuid

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding
from app.core.task_dispatch import run_video_search
from app.core.config import settings


class VideoIntelligenceAgent(BaseAgent):
    name = "video"

    def run(self, subtask: Subtask) -> List[Finding]:
        payload = run_video_search(
            subtask.case_id,
            subtask.query,
            top_k=10,
            use_rerank=False,
            clip_recall_k=50,
            final_top_k=5,
        )
        hits = payload.get("results") or []
        findings: List[Finding] = []
        for hit in hits:
            evidence_id = hit.get("evidence_id") or ""
            findings.append(
                Finding(
                    id=str(uuid.uuid4()),
                    case_id=subtask.case_id,
                    subtask_id=subtask.id,
                    agent_name=self.name,
                    claim=hit.get("claim") or f'Frame match for "{subtask.query}"',
                    confidence=float(hit.get("confidence") or 0.0),
                    source_evidence_ids=[evidence_id] if evidence_id else [],
                    timestamp_ms=hit.get("timestamp_ms"),
                    metadata={
                        **(hit.get("metadata") or {}),
                        "frame_id": hit.get("frame_id"),
                        "pipeline": (payload.get("pipeline") or {}).get("pipeline"),
                    },
                )
            )
        handoff = payload.get("biometric_handoff") or {}
        for item in handoff.get("findings") or []:
            item.setdefault("subtask_id", subtask.id)
            item.setdefault("case_id", subtask.case_id)
            item.setdefault("agent_name", "biometric")
            findings.append(Finding.model_validate(item))
        return findings
