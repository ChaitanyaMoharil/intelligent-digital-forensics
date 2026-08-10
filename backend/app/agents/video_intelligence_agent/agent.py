"""Video Intelligence Agent — CLIP search over indexed frames. [Person B]"""

from typing import List

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding
from app.agents.video_intelligence_agent.video_search import (
    search_video_frames,
    hits_to_findings,
)


class VideoIntelligenceAgent(BaseAgent):
    name = "video"

    def run(self, subtask: Subtask) -> List[Finding]:
        hits, _ = search_video_frames(
            subtask.case_id,
            subtask.query,
            use_rerank=True,
            clip_recall_k=50,
            final_top_k=5,
        )
        return hits_to_findings(subtask.case_id, subtask.id, hits)
