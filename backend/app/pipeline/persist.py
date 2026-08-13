"""Persist a completed query so reports can reuse findings. [Session 5]"""

from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import text

from app.db.database import SessionLocal


def persist_query_result(
    case_id: str,
    query: str,
    payload: dict[str, Any],
    investigator_id: Optional[str] = None,
) -> None:
    db = SessionLocal()
    try:
        db.execute(
            text(
                """
                INSERT INTO query_log (case_id, investigator_id, raw_query, decomposed_tasks, status)
                VALUES (
                    CAST(:case_id AS uuid),
                    CAST(:investigator_id AS uuid),
                    :raw_query,
                    CAST(:decomposed AS jsonb),
                    :status
                )
                """
            ),
            {
                "case_id": str(case_id),
                "investigator_id": str(investigator_id) if investigator_id else None,
                "raw_query": query,
                "decomposed": json.dumps(payload),
                "status": payload.get("status") or "completed",
            },
        )
        db.execute(
            text(
                """
                INSERT INTO agent_results (case_id, agent_name, query, result, confidence)
                VALUES (
                    CAST(:case_id AS uuid),
                    :agent_name,
                    :query,
                    CAST(:result AS jsonb),
                    :confidence
                )
                """
            ),
            {
                "case_id": str(case_id),
                "agent_name": "pipeline",
                "query": query,
                "result": json.dumps(payload),
                "confidence": payload.get("csafe", {}).get("passed_count"),
            },
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
