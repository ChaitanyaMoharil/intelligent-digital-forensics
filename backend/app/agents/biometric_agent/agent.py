"""Biometric Agent. [Person C] — TODO"""

from typing import List
from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding


class BiometricAgent(BaseAgent):
    name = "biometric"

    def run(self, subtask: Subtask) -> List[Finding]:
        raise NotImplementedError("BiometricAgent not implemented yet")
