"""Text embeddings via sentence-transformers (MiniLM → 384-d). [Person B — Phase 5]"""

from __future__ import annotations

from typing import List

from app.core.config import settings

_model = None


def _load_model():
    global _model
    if _model is not None:
        return
    from sentence_transformers import SentenceTransformer

    _model = SentenceTransformer(settings.TEXT_EMBED_MODEL)


def embed_text(text: str) -> List[float]:
    _load_model()
    vector = _model.encode(text.strip() or " ", normalize_embeddings=True)
    return vector.astype("float32").tolist()


def embed_texts(texts: List[str]) -> List[List[float]]:
    _load_model()
    cleaned = [t.strip() or " " for t in texts]
    vectors = _model.encode(cleaned, normalize_embeddings=True)
    return [v.astype("float32").tolist() for v in vectors]
