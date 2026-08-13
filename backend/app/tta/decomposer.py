"""Query -> List[Subtask] using Contract A."""

import json
import uuid
from typing import List

from app.chat_manager.ollama_client import OllamaClient
from app.contracts.subtask import Subtask
from app.core.config import settings

from app.tta.prompts import (
    DECOMPOSE_SYSTEM_PROMPT,
    SUBTASK_JSON_SCHEMA,
    build_decompose_prompt,
)

from app.tta.redis_cache import (
    get_cached_subtasks,
    make_query_hash,
    set_cached_subtasks,
)
from app.tta.evidence_bind import bind_evidence_to_subtasks


def _mock_subtasks(
    case_id: str,
    query: str,
) -> List[Subtask]:

    q = query.lower()

    tasks = []

    def add(
        agent: str,
        what: str,
    ):

        tasks.append(
            Subtask(
                id=str(uuid.uuid4()),
                case_id=case_id,
                query=query,
                who=None,
                what=what,
                when=None,
                where=None,
                why="answer investigator query",
                how=agent,
                target_agent=agent,
                priority=1,
                context_hints=[],
            )
        )

    if any(
        word in q
        for word in [
            "video",
            "cctv",
            "camera",
            "frame",
            "footage",
            "people",
            "standing",
            "entrance",
            "clip",
        ]
    ):
        add(
            "video",
            "video evidence relevant to query",
        )

    if any(
        word in q
        for word in [
            "face",
            "person",
            "who",
            "suspect",
            "identity",
            "match",
            "biometric",
        ]
    ):
        add(
            "biometric",
            "match reference/suspect photo against case images and frames",
        )

    if any(
        word in q
        for word in [
            "log",
            "csv",
            "ip",
            "login",
            "browser",
            "artifact",
            "artefact",
        ]
    ):
        add(
            "coder",
            "structured/log evidence",
        )

    if any(
        word in q
        for word in [
            "message",
            "chat",
            "whatsapp",
            "transcript",
            "text",
            "search",
        ]
    ):
        add(
            "vector",
            "textual/semantic evidence",
        )

    if not tasks:

        add(
            "vector",
            "case evidence relevant to query",
        )

    return tasks


async def decompose(
    case_id: str,
    query: str,
    case_context: str = "",
) -> List[Subtask]:

    query_hash = make_query_hash(query)

    if not settings.LLM_MOCK:
        cached = get_cached_subtasks(
            case_id,
            query_hash,
        )
        if cached:
            return bind_evidence_to_subtasks(case_id, cached)

    # =========================
    # Dell development
    # =========================

    if settings.LLM_MOCK:

        subtasks = _mock_subtasks(
            case_id,
            query,
        )
        return bind_evidence_to_subtasks(case_id, subtasks)

    # =========================
    # Real LLaMA
    # =========================

    client = OllamaClient()

    last_error = None

    for _ in range(
        settings.TTA_MAX_RETRIES
    ):

        try:

            raw = await client.chat(
                [
                    {
                        "role": "system",
                        "content":
                            DECOMPOSE_SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content":
                            build_decompose_prompt(
                                case_id,
                                query,
                                case_context,
                            ),
                    },
                ],
                format_schema=SUBTASK_JSON_SCHEMA,
                temperature=0.0,
            )

            data = json.loads(raw)

            if (
                not isinstance(data, list)
                or not data
            ):
                raise ValueError(
                    "TTA output must be "
                    "a non-empty JSON array"
                )

            subtasks = [
                Subtask.model_validate(item)
                for item in data
            ]

            for subtask in subtasks:

                if subtask.case_id != case_id:

                    raise ValueError(
                        "TTA returned a subtask "
                        "for the wrong case"
                    )

            subtasks = bind_evidence_to_subtasks(case_id, subtasks)

            set_cached_subtasks(
                case_id,
                query_hash,
                subtasks,
            )

            return subtasks

        except Exception as exc:

            last_error = exc

    raise ValueError(
        "TTA failed to produce valid "
        f"Contract A output: {last_error}"
    )