"""Face detection + embedding via InsightFace (buffalo_l, pretrained).

A single, lazily-initialized, reusable FaceAnalysis instance is shared by
face_match.py / agent.py so the model is loaded once per process rather
than per call. No custom detector/model training is performed.
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import numpy as np

_analyzer_lock = threading.Lock()
_analyzer = None  # lazily-created insightface.app.FaceAnalysis singleton


def get_face_analyzer(ctx_id: int = -1):
    """Return the shared InsightFace FaceAnalysis instance, creating it on
    first use.

    ctx_id: -1 for CPU, >=0 for a specific GPU id (InsightFace/ONNXRuntime
    convention). Kept CPU-safe by default so the MVP runs without a GPU.
    """
    global _analyzer
    if _analyzer is not None:
        return _analyzer

    with _analyzer_lock:
        if _analyzer is None:
            from insightface.app import FaceAnalysis

            analyzer = FaceAnalysis(name="buffalo_l")
            analyzer.prepare(ctx_id=ctx_id, det_size=(640, 640))
            _analyzer = analyzer
    return _analyzer


def detect_faces(image_path: str, ctx_id: int = -1) -> List[Dict[str, Any]]:
    """Detect faces in an image and return one entry per face:

        {
            "bbox": [x1, y1, x2, y2],
            "det_score": float,
            "embedding": np.ndarray (512-d ArcFace embedding),
            "landmarks": list | None,
        }

    Returns an empty list for images with no detected faces, and raises
    on genuinely unreadable input (missing file / not an image) so the
    caller can decide how to log/handle it.
    """
    import cv2

    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image at path: {image_path}")

    analyzer = get_face_analyzer(ctx_id=ctx_id)
    faces = analyzer.get(img)

    results: List[Dict[str, Any]] = []
    for face in faces:
        bbox = face.bbox.tolist() if hasattr(face.bbox, "tolist") else list(face.bbox)
        embedding = np.asarray(face.normed_embedding, dtype=np.float32)
        results.append(
            {
                "bbox": [float(v) for v in bbox],
                "det_score": float(getattr(face, "det_score", 0.0)),
                "embedding": embedding,
                "landmarks": (
                    face.kps.tolist() if getattr(face, "kps", None) is not None else None
                ),
            }
        )
    return results


def detect_faces_in_array(image_bgr: "np.ndarray", ctx_id: int = -1) -> List[Dict[str, Any]]:
    """Same as detect_faces() but takes an already-loaded BGR numpy array
    (e.g. a decoded MinIO download) instead of a file path."""
    analyzer = get_face_analyzer(ctx_id=ctx_id)
    faces = analyzer.get(image_bgr)

    results: List[Dict[str, Any]] = []
    for face in faces:
        bbox = face.bbox.tolist() if hasattr(face.bbox, "tolist") else list(face.bbox)
        embedding = np.asarray(face.normed_embedding, dtype=np.float32)
        results.append(
            {
                "bbox": [float(v) for v in bbox],
                "det_score": float(getattr(face, "det_score", 0.0)),
                "embedding": embedding,
                "landmarks": (
                    face.kps.tolist() if getattr(face, "kps", None) is not None else None
                ),
            }
        )
    return results
