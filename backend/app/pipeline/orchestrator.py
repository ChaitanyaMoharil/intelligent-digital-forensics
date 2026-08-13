"""Person A — Chat → TTA → Router → Fusion → C-SAFE → assembly."""

import uuid
from typing import Any, Optional

from app.chat_manager.manager import run_chat
from app.tta.decomposer import decompose
from app.router.dispatcher import dispatch
from app.core.events import publish
from app.fusion.correlator import correlate
from app.validation.csafe import filter_by_csafe, score_finding, CSAFE_THRESHOLD
from app.reporter.narrative import generate_narrative
from app.pipeline.persist import persist_query_result
from app.db.database import SessionLocal
from app.models.case import Case


def _case_title(case_id: str) -> str:
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.id == case_id).first()
        return (case.title if case else None) or f"Case {case_id}"
    finally:
        db.close()


async def run_query(
    case_id: str,
    query: str,
    investigator_id: Optional[str] = None,
) -> dict[str, Any]:

    query_id = str(uuid.uuid4())
    case_title = _case_title(case_id)

    await publish(
        case_id,
        {
            "type": "query_started",
            "query_id": query_id,
            "case_id": case_id,
        },
    )

    chat_result = await run_chat(
        case_id=case_id,
        user_message=query,
    )

    await publish(
        case_id,
        {"type": "chat_completed", "query_id": query_id},
    )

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
            "subtasks": [subtask.model_dump(mode="json") for subtask in subtasks],
        },
    )

    await publish(
        case_id,
        {"type": "routing_started", "query_id": query_id},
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

    clusters = correlate(findings)
    passed = filter_by_csafe(findings)
    narrative = generate_narrative(case_title, passed)

    finding_payloads = []
    for finding in findings:
        item = finding.model_dump(mode="json")
        csafe_score = score_finding(finding)
        item["csafe_score"] = csafe_score
        item["csafe_passed"] = csafe_score >= CSAFE_THRESHOLD
        finding_payloads.append(item)

    result = {
        "query_id": query_id,
        "case_id": case_id,
        "case_title": case_title,
        "query": query,
        "assistant_response": chat_result["assistant_response"],
        "subtasks": [subtask.model_dump(mode="json") for subtask in subtasks],
        "findings": finding_payloads,
        "clusters": clusters,
        "csafe": {
            "threshold": CSAFE_THRESHOLD,
            "submitted": len(findings),
            "passed_count": len(passed),
        },
        "narrative": narrative,
        "status": "completed",
    }

    persist_query_result(
        case_id,
        query,
        result,
        investigator_id=investigator_id,
    )

    await publish(
        case_id,
        {
            "type": "query_completed",
            "query_id": query_id,
            "result": result,
        },
    )

    return result
