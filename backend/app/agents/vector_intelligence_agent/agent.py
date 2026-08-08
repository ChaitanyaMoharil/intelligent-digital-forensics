"""Vector Intelligence Agent via rag/retriever + Qdrant. [Person B] — TODO"""

from typing import List
from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding


class VectorIntelligenceAgent(BaseAgent):
    name = "vector"

    def run(self, subtask: Subtask) -> List[Finding]:
        raise NotImplementedError("VectorIntelligenceAgent not implemented yet")
