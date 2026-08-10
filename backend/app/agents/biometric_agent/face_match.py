"""Cosine-similarity face matching against ArcFace (InsightFace) embeddings.

Single source of truth for the match threshold — do not hard-code a
threshold value anywhere else; import DEFAULT_MATCH_THRESHOLD from here
(or override it via app.core.config if the team wants it env-tunable).
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np

# Single constant, imported everywhere a threshold is needed (PART 4).
# 0.4 is InsightFace's commonly-cited ArcFace cosine-similarity operating
# point for the buffalo_l model; tune per validation data, not per call site.
DEFAULT_MATCH_THRESHOLD = 0.4


def cosine_similarity(a: "np.ndarray", b: "np.ndarray") -> float:
    """Cosine similarity between two embedding vectors, in [-1, 1].

    Returns 0.0 for degenerate (zero-norm) vectors instead of raising, so
    a bad/empty embedding degrades to "no similarity" rather than
    crashing the match pipeline.
    """
    a = np.asarray(a, dtype=np.float32).reshape(-1)
    b = np.asarray(b, dtype=np.float32).reshape(-1)
    if a.shape != b.shape:
        raise ValueError(f"Embedding shape mismatch: {a.shape} vs {b.shape}")

    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return float(np.dot(a, b) / (norm_a * norm_b))


def match_faces(
    probe_embedding: "np.ndarray",
    gallery_embeddings: List[Dict[str, Any]],
    threshold: float = DEFAULT_MATCH_THRESHOLD,
) -> List[Dict[str, Any]]:
    """Compare one probe (reference/suspect) embedding against a gallery
    of candidate face embeddings.

    gallery_embeddings: list of dicts, each at minimum containing
        {"embedding": np.ndarray, ...}. Any extra keys (bbox, frame id,
        evidence id, timestamp, etc.) are passed through untouched onto
        the result so the caller can build a Finding without a second
        lookup.

    Returns a list of dicts (one per gallery entry), each augmented with:
        {"similarity": float, "is_match": bool}
    sorted by similarity descending. Raw similarity is always returned
    alongside the boolean — callers must not treat similarity itself as
    a probability/confidence value.
    """
    results: List[Dict[str, Any]] = []
    for candidate in gallery_embeddings:
        embedding = candidate.get("embedding")
        if embedding is None:
            continue
        similarity = cosine_similarity(probe_embedding, embedding)
        enriched = dict(candidate)
        enriched["similarity"] = similarity
        enriched["is_match"] = similarity >= threshold
        results.append(enriched)

    results.sort(key=lambda r: r["similarity"], reverse=True)
    return results
