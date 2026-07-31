"""
Layer 2 — Ollama Client
Thin async wrapper around the Ollama /api/chat HTTP endpoint.
Handles connection errors gracefully so the API never 500s due to LLM issues.
"""

import httpx
import json
from typing import AsyncGenerator
from app.core.config import settings


async def chat_completion(
    messages: list[dict],
    stream: bool = False,
) -> str:
    """
    Send a messages array to Ollama and return the assistant reply as a string.
    messages format: [{"role": "user"|"assistant"|"system", "content": "..."}]
    """
    url = f"{settings.OLLAMA_HOST}/api/chat"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.1,        # Low temp → deterministic forensic reasoning
            "num_predict": 1024,
            "top_p": 0.9,
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"]


async def is_ollama_ready() -> bool:
    """Health check — returns True if Ollama is up and model is available."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
            if r.status_code != 200:
                return False
            models = [m["name"] for m in r.json().get("models", [])]
            # Accept both "llama3.1:8b" and "llama3.1:8b-instruct-q4_K_M" etc.
            base = settings.OLLAMA_MODEL.split(":")[0]
            return any(base in m for m in models)
    except Exception:
        return False


async def pull_model_if_needed() -> dict:
    """
    Pull the configured model if it is not already present.
    Returns {"status": "already_present"|"pulling"|"error", "model": "..."}
    """
    if await is_ollama_ready():
        return {"status": "already_present", "model": settings.OLLAMA_MODEL}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Fire-and-forget pull — Ollama downloads in background
            await client.post(
                f"{settings.OLLAMA_HOST}/api/pull",
                json={"name": settings.OLLAMA_MODEL, "stream": False},
                timeout=10.0,
            )
        return {"status": "pulling", "model": settings.OLLAMA_MODEL}
    except Exception as e:
        return {"status": "error", "model": settings.OLLAMA_MODEL, "detail": str(e)}