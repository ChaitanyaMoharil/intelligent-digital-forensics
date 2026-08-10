"""Qdrant helpers for Person B video/text indexing."""

from typing import Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
from app.core.config import settings

_client: Optional[QdrantClient] = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
    return _client


def video_frames_collection_name(case_id: str) -> str:
    return f"video_frames_{str(case_id).replace('-', '_')}"


def ensure_collection(name: str, vector_size: Optional[int] = None) -> None:
    size = vector_size or settings.CLIP_VECTOR_SIZE
    client = get_qdrant_client()
    existing = {c.name for c in client.get_collections().collections}
    if name in existing:
        return
    client.create_collection(
        collection_name=name,
        vectors_config=qm.VectorParams(size=size, distance=qm.Distance.COSINE),
    )


def text_chunks_collection_name(case_id: str) -> str:
    return f"text_chunks_{str(case_id).replace('-', '_')}"


def ensure_video_frames_collection(case_id: str) -> str:
    name = video_frames_collection_name(case_id)
    ensure_collection(name, vector_size=settings.CLIP_VECTOR_SIZE)
    return name


def ensure_text_chunks_collection(case_id: str) -> str:
    name = text_chunks_collection_name(case_id)
    ensure_collection(name, vector_size=settings.TEXT_VECTOR_SIZE)
    return name
