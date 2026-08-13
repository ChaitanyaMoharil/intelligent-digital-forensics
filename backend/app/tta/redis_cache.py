"""Redis cache for TTA decompositions."""

import hashlib
import json
from typing import List, Optional

import redis

from app.core.config import settings
from app.contracts.subtask import Subtask


def make_query_hash(query: str) -> str:

    return hashlib.sha256(
        query.strip()
        .lower()
        .encode("utf-8")
    ).hexdigest()


def _key(
    case_id: str,
    query_hash: str,
) -> str:

    return (
        f"idf:tta:"
        f"{case_id}:"
        f"{query_hash}"
    )


def get_cached_subtasks(
    case_id: str,
    query_hash: str,
) -> Optional[List[Subtask]]:

    client = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
    )

    try:

        raw = client.get(
            _key(case_id, query_hash)
        )

        if not raw:
            return None

        return [
            Subtask.model_validate(item)
            for item in json.loads(raw)
        ]

    finally:
        client.close()


def set_cached_subtasks(
    case_id: str,
    query_hash: str,
    subtasks: List[Subtask],
) -> None:

    client = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
    )

    try:

        payload = json.dumps(
            [
                item.model_dump(mode="json")
                for item in subtasks
            ]
        )

        client.setex(
            _key(case_id, query_hash),
            settings.TTA_CACHE_TTL_SECONDS,
            payload,
        )

    finally:
        client.close()