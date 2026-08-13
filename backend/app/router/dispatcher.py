"""Static dictionary-based task dispatcher.

Agents are imported lazily so FastAPI can start without torch / InsightFace
(those live in the celery image or are optional on first biometric call).
"""

import asyncio
from typing import Dict, List

from app.agents.base_agent import BaseAgent
from app.contracts.subtask import Subtask
from app.contracts.finding import Finding

_AGENT_REGISTRY: Dict[str, BaseAgent] | None = None


def _get_registry() -> Dict[str, BaseAgent]:
    global _AGENT_REGISTRY
    if _AGENT_REGISTRY is not None:
        return _AGENT_REGISTRY

    from app.agents.coder_agent.agent import CoderAgent
    from app.agents.vector_intelligence_agent.agent import VectorIntelligenceAgent
    from app.agents.video_intelligence_agent.agent import VideoIntelligenceAgent
    from app.agents.biometric_agent.dispatch_agent import BiometricDispatchAgent

    _AGENT_REGISTRY = {
        "video": VideoIntelligenceAgent(),
        "vector": VectorIntelligenceAgent(),
        "coder": CoderAgent(),
        "biometric": BiometricDispatchAgent(),
    }
    return _AGENT_REGISTRY


async def _run_agent(agent: BaseAgent, subtask: Subtask) -> List[Finding]:
    return await asyncio.to_thread(agent.run, subtask)


async def dispatch(subtasks: List[Subtask]) -> List[Finding]:
    if not subtasks:
        return []

    registry = _get_registry()
    tasks = []

    for subtask in subtasks:
        agent = registry.get(subtask.target_agent)
        if agent is None:
            raise ValueError(f"Unknown target_agent: {subtask.target_agent}")
        tasks.append(_run_agent(agent, subtask))

    results = await asyncio.gather(*tasks, return_exceptions=True)

    findings: List[Finding] = []
    for result in results:
        if isinstance(result, Exception):
            continue
        findings.extend(result)

    return findings
