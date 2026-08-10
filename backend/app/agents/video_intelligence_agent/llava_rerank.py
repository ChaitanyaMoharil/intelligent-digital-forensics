"""LLaVA re-rank: CLIP top-N → LLaVA top-K via Ollama vision. [Person B — Phase 4]"""

from __future__ import annotations

import base64
import re
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.core.minio_client import minio_client, EVIDENCE_BUCKET

_YES_RE = re.compile(r"\byes\b", re.I)
_NO_RE = re.compile(r"\bno\b", re.I)


def ollama_available() -> bool:
    base = settings.ollama_endpoint
    if not base:
        return False
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=5.0)
        return resp.status_code == 200
    except Exception:
        return False


def _load_frame_bytes(minio_path: Optional[str]) -> Optional[bytes]:
    if not minio_path:
        return None
    try:
        obj = minio_client.get_object(EVIDENCE_BUCKET, minio_path)
        data = obj.read()
        obj.close()
        obj.release_conn()
        return data
    except Exception:
        return None


def _llava_yes_no_score(image_bytes: bytes, query: str) -> tuple[float, str]:
    """Ask LLaVA (Ollama) if frame matches query. Returns (score 0-1, raw response)."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        f'Does this CCTV frame clearly show: "{query}"? '
        "Answer with only YES or NO."
    )

    payload = {
        "model": settings.OLLAMA_VISION_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt,
                "images": [b64],
            }
        ],
        "stream": False,
    }

    resp = httpx.post(
        f"{settings.ollama_endpoint}/api/chat",
        json=payload,
        timeout=settings.OLLAMA_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()
    body = resp.json()
    text = (body.get("message") or {}).get("content", "").strip()

    if _YES_RE.search(text) and not _NO_RE.search(text):
        return 1.0, text
    if _NO_RE.search(text) and not _YES_RE.search(text):
        return 0.0, text
    # Ambiguous — partial credit
    if _YES_RE.search(text):
        return 0.5, text
    return 0.0, text


def _combined_score(clip_score: float, llava_score: float) -> float:
    w_clip = settings.RERANK_CLIP_WEIGHT
    w_llava = settings.RERANK_LLAVA_WEIGHT
    return max(0.0, min(1.0, w_clip * clip_score + w_llava * llava_score))


def rerank_frames(
    clip_hits: List[Dict[str, Any]],
    query: str,
    top_k: int = 5,
) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Re-score CLIP candidates with LLaVA vision.
    Returns (top_k hits, pipeline metadata).
    """
    pipeline: Dict[str, Any] = {
        "pipeline": "clip",
        "clip_candidates": len(clip_hits),
        "llava_available": False,
        "llava_model": settings.OLLAMA_VISION_MODEL,
        "rerank_skipped": True,
    }

    if not clip_hits:
        return [], pipeline

    if not settings.USE_LLAVA_RERANK or not settings.ollama_endpoint or not ollama_available():
        trimmed = clip_hits[:top_k]
        for i, hit in enumerate(trimmed, start=1):
            hit["rank"] = i
            hit["metadata"] = {
                **(hit.get("metadata") or {}),
                "rerank_stage": "clip_only",
            }
        pipeline["final_count"] = len(trimmed)
        return trimmed, pipeline

    pipeline["pipeline"] = "clip+llava"
    pipeline["llava_available"] = True
    pipeline["rerank_skipped"] = False

    scored: List[Dict[str, Any]] = []
    for hit in clip_hits:
        minio_path = (hit.get("metadata") or {}).get("minio_path")
        image_bytes = _load_frame_bytes(minio_path)
        clip_score = float(hit.get("confidence", 0.0))

        if not image_bytes:
            llava_score, llava_text = 0.0, "image unavailable"
        else:
            try:
                llava_score, llava_text = _llava_yes_no_score(image_bytes, query)
            except Exception as exc:
                llava_score, llava_text = 0.0, f"llava error: {exc}"

        combined = _combined_score(clip_score, llava_score)
        enriched = {
            **hit,
            "confidence": round(combined, 4),
            "claim": (
                f'Frame #{hit["frame_number"]} at {hit["timestamp_ms"] / 1000:.1f}s — '
                f'LLaVA: {"YES" if llava_score >= 0.5 else "NO"} for "{query}" '
                f"(combined {combined:.2f})"
            ),
            "metadata": {
                **(hit.get("metadata") or {}),
                "rerank_stage": "clip+llava",
                "clip_score": clip_score,
                "llava_score": llava_score,
                "llava_response": llava_text[:200],
                "llava_verified": llava_score >= 0.5,
            },
        }
        scored.append(enriched)

    scored.sort(key=lambda h: h["confidence"], reverse=True)
    final = scored[:top_k]
    for i, hit in enumerate(final, start=1):
        hit["rank"] = i

    pipeline["final_count"] = len(final)
    return final, pipeline
