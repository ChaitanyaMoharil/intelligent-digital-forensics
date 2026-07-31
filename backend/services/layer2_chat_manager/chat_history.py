"""
Layer 2 — Chat History Manager
Stores and retrieves per-case conversation history in Redis.
Key pattern: chat:history:{case_id}   → JSON list of messages
             chat:context:{case_id}   → JSON dict of forensic context
"""

import json
import redis as redis_lib
from typing import Optional
from app.core.config import settings

# ── Redis connection (reuse the same REDIS_URL already in .env) ─────────────
_redis_client: Optional[redis_lib.Redis] = None


def get_redis() -> redis_lib.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis_lib.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


# ── History helpers ─────────────────────────────────────────────────────────

def _history_key(case_id: str) -> str:
    return f"chat:history:{case_id}"


def _context_key(case_id: str) -> str:
    return f"chat:context:{case_id}"


def get_history(case_id: str) -> list[dict]:
    """Return the full conversation history for a case (oldest first)."""
    r = get_redis()
    raw = r.get(_history_key(case_id))
    if not raw:
        return []
    return json.loads(raw)


def append_message(case_id: str, role: str, content: str) -> None:
    """Append a single message to the case history and refresh TTL."""
    r = get_redis()
    history = get_history(case_id)
    history.append({"role": role, "content": content})

    # Trim to max window to avoid unbounded growth
    if len(history) > settings.CHAT_MAX_HISTORY:
        history = history[-settings.CHAT_MAX_HISTORY :]

    r.set(_history_key(case_id), json.dumps(history), ex=settings.CHAT_HISTORY_TTL)


def clear_history(case_id: str) -> None:
    """Delete the history for a case (e.g. when case is archived)."""
    r = get_redis()
    r.delete(_history_key(case_id))
    r.delete(_context_key(case_id))


def get_forensic_context(case_id: str) -> dict:
    """Return stored forensic context for the case."""
    r = get_redis()
    raw = r.get(_context_key(case_id))
    if not raw:
        return {}
    return json.loads(raw)


def set_forensic_context(case_id: str, context: dict) -> None:
    """Persist updated forensic context for the case."""
    r = get_redis()
    r.set(_context_key(case_id), json.dumps(context), ex=settings.CHAT_HISTORY_TTL)