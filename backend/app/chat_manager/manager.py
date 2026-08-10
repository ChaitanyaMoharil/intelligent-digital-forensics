"""Chat Manager: case context + Ollama/LLaMA."""

from typing import Dict

from app.chat_manager.ollama_client import OllamaClient
from app.chat_manager.prompts import (
    SYSTEM_PROMPT,
    build_chat_prompt,
)

from app.core.config import settings
from app.db.database import SessionLocal

from app.models.case import Case
from app.models.evidence import EvidenceFile


def _build_case_context(case_id: str) -> str:

    db = SessionLocal()

    try:

        case = (
            db.query(Case)
            .filter(Case.id == case_id)
            .first()
        )

        if not case:
            raise ValueError(
                f"Case {case_id} not found"
            )

        evidence = (
            db.query(EvidenceFile)
            .filter(
                EvidenceFile.case_id == case.id
            )
            .order_by(
                EvidenceFile.ingested_at.asc()
            )
            .all()
        )

        lines = [
            f"Case ID: {case.id}",
            f"Case number: {case.case_number}",
            f"Title: {case.title}",
            f"Description: {case.description or 'N/A'}",
            f"Status: {case.status}",
            f"Suspect: {case.suspect_name or 'N/A'}",
            "",
            "Evidence inventory:",
        ]

        if evidence:

            for item in evidence:

                lines.append(
                    f"- evidence_id={item.id}; "
                    f"file={item.original_filename}; "
                    f"type={item.file_type}; "
                    f"hash={item.sha256_hash}"
                )

        else:

            lines.append(
                "- No evidence files uploaded yet."
            )

        return "\n".join(lines)

    finally:
        db.close()


def run_chat(
    case_id: str,
    user_message: str,
) -> Dict:

    case_context = _build_case_context(
        case_id
    )

    # =========================
    # Local development mode
    # =========================

    if settings.LLM_MOCK:

        response = (
            "Mock Chat Manager response. "
            "The investigator query has been "
            "received and is ready for task "
            "decomposition."
        )

    # =========================
    # Real LLaMA / Ollama
    # =========================

    else:

        client = OllamaClient()

        response = client.chat(
            [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": build_chat_prompt(
                        case_context,
                        user_message,
                    ),
                },
            ],
            temperature=0.0,
        )

    return {
        "case_id": case_id,
        "query": user_message,
        "assistant_response": response,
        "case_context": case_context,

        # IMPORTANT:
        # TTA receives the investigator's original query,
        # not the Chat Manager's natural-language answer.
        "query_for_tta": user_message,
    }