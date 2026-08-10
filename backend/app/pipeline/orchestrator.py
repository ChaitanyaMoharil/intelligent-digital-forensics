"""Person A — Chat → TTA → Router → Assembly pipeline."""

import uuid
from typing import Any

from app.chat_manager.manager import run_chat
from app.tta.decomposer import decompose
from app.router.dispatcher import dispatch
from app.core.events import publish


async def run_query(
    case_id: str,
    query: str,
) -> dict[str, Any]:

    query_id = str(uuid.uuid4())

    await publish(
        case_id,
        {
            "type": "query_started",
            "query_id": query_id,
            "case_id": case_id,
        },
    )

    # --------------------------------------------------
    # 1. Chat Manager
    # --------------------------------------------------

    chat_result = await run_chat(
        case_id=case_id,
        user_message=query,
    )

    await publish(
        case_id,
        {
            "type": "chat_completed",
            "query_id": query_id,
        },
    )

    # --------------------------------------------------
    # 2. TTA
    # --------------------------------------------------

    subtasks = await decompose(
        case_id=case_id,
        query=chat_result["query_for_tta"],
        case_context=chat_result["case_context"],
    )

    await publish(
        case_id,
        {
            "type": "tta_completed",
            "query_id": query_id,
            "subtask_count": len(subtasks),
            "subtasks": [
                subtask.model_dump(mode="json")
                for subtask in subtasks
            ],
        },
    )

    # --------------------------------------------------
    # 3. Router
    # --------------------------------------------------

    await publish(
        case_id,
        {
            "type": "routing_started",
            "query_id": query_id,
        },
    )

    findings = await dispatch(subtasks)

    await publish(
        case_id,
        {
            "type": "routing_completed",
            "query_id": query_id,
            "finding_count": len(findings),
        },
    )

    # --------------------------------------------------
    # 4. Final assembly
    # --------------------------------------------------

    result = {
        "query_id": query_id,
        "case_id": case_id,
        "query": query,
        "assistant_response": chat_result[
            "assistant_response"
        ],
        "subtasks": [
            subtask.model_dump(mode="json")
            for subtask in subtasks
        ],
        "findings": [
            finding.model_dump(mode="json")
            for finding in findings
        ],
        "status": "completed",
    }

    await publish(
        case_id,
        {
            "type": "query_completed",
            "query_id": query_id,
            "result": result,
        },
    )

    return result