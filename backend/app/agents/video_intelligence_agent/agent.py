"""Video Intelligence Agent. [Person B] — TODO"""

from typing import List
from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding


class VideoIntelligenceAgent(BaseAgent):
    name = "video"

    def run(self, subtask: Subtask) -> List[Finding]:
        raise NotImplementedError("VideoIntelligenceAgent not implemented yet")
