from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from app.core.config import settings
from typing import List, Dict, Any
import uuid

COLLECTION_NAME = "idf_evidence"
VECTOR_SIZE = 384          # all-MiniLM-L6-v2 produces 384-dim vectors


def get_qdrant_client() -> QdrantClient:
    return QdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT
    )


def ensure_collection_exists(client: QdrantClient):
    """Create the collection if it doesn't exist yet."""
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE
            )
        )


def upsert_chunks(
    client: QdrantClient,
    chunks: List[Dict[str, Any]]
) -> int:
    """
    Upsert a list of chunks into Qdrant.

    Each chunk dict must have:
      - vector: List[float]   (384 floats from embedder)
      - case_id: str
      - evidence_id: str
      - original_filename: str
      - file_type: str
      - chunk_text: str
      - chunk_index: int
      - page_number: int | None
      - timestamp_start: float | None   (seconds, for audio/video transcripts)
      - timestamp_end: float | None
    """
    ensure_collection_exists(client)

    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=chunk["vector"],
            payload={
                "case_id": chunk["case_id"],
                "evidence_id": chunk["evidence_id"],
                "original_filename": chunk["original_filename"],
                "file_type": chunk["file_type"],
                "chunk_text": chunk["chunk_text"],
                "chunk_index": chunk["chunk_index"],
                "page_number": chunk.get("page_number"),
                "timestamp_start": chunk.get("timestamp_start"),
                "timestamp_end": chunk.get("timestamp_end"),
            }
        )
        for chunk in chunks
    ]

    client.upsert(collection_name=COLLECTION_NAME, points=points)
    return len(points)


def delete_evidence_chunks(client: QdrantClient, evidence_id: str):
    """Remove all Qdrant points for a specific evidence file."""
    from qdrant_client.models import Filter, FieldCondition, MatchValue
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=Filter(
            must=[
                FieldCondition(
                    key="evidence_id",
                    match=MatchValue(value=evidence_id)
                )
            ]
        )
    )


def search_chunks(
    client: QdrantClient,
    query_vector: List[float],
    case_id: str,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """
    Search for top-K most relevant chunks for a query,
    filtered to a specific case only.
    """
    from qdrant_client.models import Filter, FieldCondition, MatchValue

    results = client.search(
        collection_name=COLLECTION_NAME,
        query_vector=query_vector,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="case_id",
                    match=MatchValue(value=case_id)
                )
            ]
        ),
        limit=top_k,
        with_payload=True
    )

    return [
        {
            "score": round(hit.score, 4),
            "chunk_text": hit.payload["chunk_text"],
            "source": hit.payload["original_filename"],
            "file_type": hit.payload["file_type"],
            "evidence_id": hit.payload["evidence_id"],
            "page_number": hit.payload.get("page_number"),
            "timestamp_start": hit.payload.get("timestamp_start"),
            "timestamp_end": hit.payload.get("timestamp_end"),
            "chunk_index": hit.payload.get("chunk_index"),
        }
        for hit in results
    ]