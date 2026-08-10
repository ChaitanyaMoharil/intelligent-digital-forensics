"""Create Qdrant collections for IDF.

Usage (from repo root, with Qdrant up):
  python infra/qdrant/collections_init.py
"""

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
import os

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))

# Shared text collection; per-case video frame collections: video_frames_{case_id}
TEXT_CHUNKS = "text_chunks"
VECTOR_SIZE = 512  # adjust when CLIP/embedding model is fixed


def ensure_collection(client: QdrantClient, name: str, size: int = VECTOR_SIZE) -> None:
    existing = {c.name for c in client.get_collections().collections}
    if name in existing:
        print(f"exists: {name}")
        return
    client.create_collection(
        collection_name=name,
        vectors_config=qm.VectorParams(size=size, distance=qm.Distance.COSINE),
    )
    print(f"created: {name}")


def video_frames_collection_name(case_id: str) -> str:
    return f"video_frames_{str(case_id).replace('-', '_')}"


def ensure_video_frames_collection(client: QdrantClient, case_id: str) -> None:
    ensure_collection(client, video_frames_collection_name(case_id))


def main() -> None:
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    ensure_collection(client, TEXT_CHUNKS)
    print("Qdrant collections init done.")


if __name__ == "__main__":
    main()
