"""Chat Manager — investigator query -> LLaMA response."""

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
            raise ValueError(f"Case {case_id} not found")

        evidence = (
            db.query(EvidenceFile)
            .filter(EvidenceFile.case_id == case.id)
            .order_by(EvidenceFile.ingested_at.asc())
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
            lines.append("- No evidence files uploaded yet.")

        return "\n".join(lines)

    finally:
        db.close()


async def run_chat(
    case_id: str,
    user_message: str,
) -> Dict:
    """
    Chat Manager entry point.

    Important:
    The original investigator query is preserved in
    query_for_tta and is NOT replaced by the LLM response.
    """

    case_context = _build_case_context(case_id)

    if settings.LLM_MOCK:
        response = (
            "I understand the investigator request. "
            "The query is ready for forensic task decomposition."
        )
    else:
        client = OllamaClient()

        response = await client.chat(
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
        "query_for_tta": user_message,
    }