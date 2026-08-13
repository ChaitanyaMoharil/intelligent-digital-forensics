"""Static dictionary-based task dispatcher."""

import asyncio
from typing import Dict, List

from app.agents.base_agent import BaseAgent
from app.agents.coder_agent.agent import CoderAgent
from app.agents.vector_intelligence_agent.agent import (
    VectorIntelligenceAgent,
)
from app.agents.video_intelligence_agent.agent import (
    VideoIntelligenceAgent,
)
from app.agents.biometric_agent.agent import (
    BiometricAgent,
)

from app.contracts.subtask import Subtask
from app.contracts.finding import Finding


AGENT_REGISTRY: Dict[str, BaseAgent] = {
    "video": VideoIntelligenceAgent(),
    "vector": VectorIntelligenceAgent(),
    "coder": CoderAgent(),
    "biometric": BiometricAgent(),
}


async def _run_agent(
    agent: BaseAgent,
    subtask: Subtask,
) -> List[Finding]:

    # Current agents are synchronous.
    # Run them outside the event loop.
    return await asyncio.to_thread(
        agent.run,
        subtask,
    )


async def dispatch(
    subtasks: List[Subtask],
) -> List[Finding]:

    if not subtasks:
        return []

    tasks = []

    for subtask in subtasks:

        agent = AGENT_REGISTRY.get(
            subtask.target_agent
        )

        if agent is None:
            raise ValueError(
                f"Unknown target_agent: "
                f"{subtask.target_agent}"
            )

        tasks.append(
            _run_agent(
                agent,
                subtask,
            )
        )

    results = await asyncio.gather(
        *tasks,
        return_exceptions=True,
    )

    findings: List[Finding] = []

    for result in results:

        print("ROUTER RESULT:", repr(result))

        if isinstance(result, Exception):
            print(
                "AGENT ERROR:",
                type(result).__name__,
                str(result),
            )
            continue

        findings.extend(result)

    return findings