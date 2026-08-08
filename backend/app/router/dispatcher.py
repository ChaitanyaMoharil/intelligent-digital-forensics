"""Dict-based dispatcher (replaces MCTS). asyncio.gather over agents. [Person A] — TODO"""

from typing import Dict, List
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding

# Router map — wire real agent instances when ready
AGENT_REGISTRY: Dict[str, object] = {
    "video": None,
    "vector": None,
    "coder": None,
    "biometric": None,
}


async def dispatch(subtasks: List[Subtask]) -> List[Finding]:
    raise NotImplementedError("router.dispatcher not implemented yet")
