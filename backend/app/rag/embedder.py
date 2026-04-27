"""
Singleton wrapper around sentence-transformers.
The model is loaded once at startup and reused for all requests.
all-MiniLM-L6-v2 is small (80MB), runs on CPU, fast enough for i3.
"""
from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

_model: SentenceTransformer | None = None


def get_embedder() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Embed a list of text strings.
    Returns a list of 384-dim float vectors.
    Batch size 32 is safe on an i3.
    """
    model = get_embedder()
    embeddings = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=False,
        normalize_embeddings=True       # cosine similarity works best with L2-normalised vectors
    )
    return embeddings.tolist()


def embed_query(query: str) -> List[float]:
    """Embed a single query string."""
    return embed_texts([query])[0]