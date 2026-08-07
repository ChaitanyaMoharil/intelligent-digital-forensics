"""Abstract agent interface. All agents implement run(subtask) -> List[Finding]."""

from abc import ABC, abstractmethod
from typing import List
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding


class BaseAgent(ABC):
    name: str = "base"

    @abstractmethod
    def run(self, subtask: Subtask) -> List[Finding]:
        """Execute one subtask and return contract-compliant findings."""
        raise NotImplementedError
