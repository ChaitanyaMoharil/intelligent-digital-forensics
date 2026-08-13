"""Async HTTP client for Ollama."""

from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.base_url = (
            base_url or settings.OLLAMA_BASE_URL
        ).rstrip("/")

        self.model = model or settings.OLLAMA_MODEL

    async def chat(
        self,
        messages: List[Dict[str, str]],
        *,
        format_schema: Optional[Dict[str, Any]] = None,
        temperature: float = 0.0,
    ) -> str:

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        if format_schema:
            payload["format"] = format_schema

        try:
            async with httpx.AsyncClient(
                timeout=settings.OLLAMA_TIMEOUT_SECONDS
            ) as client:

                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )

                response.raise_for_status()

        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Ollama request failed: {exc}"
            ) from exc

        data = response.json()

        content = (
            data.get("message", {})
            .get("content")
        )

        if not isinstance(content, str):
            raise OllamaError(
                "Ollama returned no message.content"
            )

        return content

    async def is_ready(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(
                    f"{self.base_url}/api/tags"
                )

                if response.status_code != 200:
                    return False

                models = [
                    model["name"]
                    for model in response.json().get(
                        "models", []
                    )
                ]

                return any(
                    self.model in model
                    for model in models
                )

        except Exception:
            return False