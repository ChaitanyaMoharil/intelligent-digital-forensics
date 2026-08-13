"""API-side biometric agent — queues Person C's InsightFace run on Celery."""

from typing import List

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding
from app.core.task_dispatch import run_biometric


class BiometricDispatchAgent(BaseAgent):
    name = "biometric"

    def run(self, subtask: Subtask) -> List[Finding]:
        return run_biometric(subtask)
