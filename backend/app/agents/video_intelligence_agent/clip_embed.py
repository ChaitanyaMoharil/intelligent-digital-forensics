"""CLIP image/text embeddings via open-clip (ViT-B-32 → 512-d). [Person B]"""

from __future__ import annotations

import io
from typing import List, Optional

import numpy as np
from PIL import Image
from app.core.config import settings

_model = None
_preprocess = None
_tokenizer = None
_device = None


def _load_model():
    global _model, _preprocess, _tokenizer, _device
    if _model is not None:
        return

    import torch
    import open_clip

    _device = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        _model, _, _preprocess = open_clip.create_model_and_transforms(
            settings.CLIP_MODEL_NAME,
            pretrained=settings.CLIP_PRETRAINED,
            device=_device,
        )
    except Exception as exc:
        raise RuntimeError(
            "Failed to load CLIP weights (first run downloads ~354MB). "
            "Wait for celery download to finish, check internet/DNS, then retry. "
            f"Detail: {exc}"
        ) from exc
    _tokenizer = open_clip.get_tokenizer(settings.CLIP_MODEL_NAME)
    _model.eval()


def embed_image_bytes(image_bytes: bytes) -> List[float]:
    import torch

    _load_model()
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image_tensor = _preprocess(image).unsqueeze(0).to(_device)
    with torch.no_grad():
        features = _model.encode_image(image_tensor)
        features = features / features.norm(dim=-1, keepdim=True)
    return features.cpu().numpy()[0].astype(np.float32).tolist()


def embed_image_path(path: str) -> List[float]:
    with open(path, "rb") as f:
        return embed_image_bytes(f.read())


def embed_text(text: str) -> List[float]:
    import torch

    _load_model()
    tokens = _tokenizer([text]).to(_device)
    with torch.no_grad():
        features = _model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)
    return features.cpu().numpy()[0].astype(np.float32).tolist()


def embed_frames(frame_paths: list) -> list:
    return [embed_image_path(p) for p in frame_paths]
