"""Attach real case evidence IDs to TTA subtasks. TTA must never invent IDs."""

from __future__ import annotations

import uuid
from typing import List, Optional, Tuple

from app.contracts.subtask import Subtask
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.models.frame import Frame

_REF_HINTS = ("suspect", "reference", "ref_", "mugshot", "probe", "id_photo")
_MAX_FRAMES = 8
_MAX_PROBES = 6


def _filename_is_reference(name: str) -> bool:
    lower = (name or "").lower()
    return any(hint in lower for hint in _REF_HINTS)


def _role(image: EvidenceFile) -> str:
    return (getattr(image, "evidence_role", None) or "auto").strip().lower()


def _case_inventory(case_id: str) -> Tuple[List[EvidenceFile], List[EvidenceFile], List[str]]:
    db = SessionLocal()
    try:
        evidence = (
            db.query(EvidenceFile)
            .filter(EvidenceFile.case_id == case_id)
            .order_by(EvidenceFile.ingested_at.asc())
            .all()
        )
        images = [e for e in evidence if e.file_type == "image"]
        documents = [e for e in evidence if e.file_type == "document"]
        video_ids = [e.id for e in evidence if e.file_type == "video"]
        frames: List[str] = []
        if video_ids:
            rows = (
                db.query(Frame.id)
                .filter(Frame.evidence_file_id.in_(video_ids))
                .order_by(Frame.frame_number.asc())
                .limit(_MAX_FRAMES)
                .all()
            )
            frames = [str(row[0]) for row in rows]
        return images, documents, frames
    finally:
        db.close()


def split_probes_and_gallery(
    images: List[EvidenceFile],
) -> Tuple[List[EvidenceFile], List[EvidenceFile]]:
    """Investigator-marked suspects first; else filename hints; else first image."""
    marked_suspect = [e for e in images if _role(e) == "suspect"]
    marked_scene = [e for e in images if _role(e) == "scene"]
    unmarked = [e for e in images if _role(e) not in ("suspect", "scene")]

    if marked_suspect:
        hinted = [e for e in unmarked if _filename_is_reference(e.original_filename)]
        probes = (marked_suspect + hinted)[:_MAX_PROBES]
        probe_ids = {str(p.id) for p in probes}
        gallery = marked_scene + [e for e in unmarked if str(e.id) not in probe_ids]
        return probes, gallery

    hinted = [e for e in images if _filename_is_reference(e.original_filename)]
    probes = (hinted or images[:1])[:_MAX_PROBES]
    probe_ids = {str(p.id) for p in probes}
    gallery = [e for e in images if str(e.id) not in probe_ids]
    return probes, gallery


def get_reference_image_id(case_id: str) -> Optional[str]:
    images, _, _ = _case_inventory(case_id)
    probes, _ = split_probes_and_gallery(images)
    return str(probes[0].id) if probes else None


def get_reference_image_ids(case_id: str) -> List[str]:
    images, _, _ = _case_inventory(case_id)
    probes, _ = split_probes_and_gallery(images)
    return [str(p.id) for p in probes]


def bind_evidence_to_subtasks(case_id: str, subtasks: List[Subtask]) -> List[Subtask]:
    """Fill IDs from live inventory. One biometric subtask becomes one per suspect."""
    if not subtasks:
        return subtasks

    images, documents, frames = _case_inventory(case_id)
    probes, gallery = split_probes_and_gallery(images)
    gallery_ids = [str(g.id) for g in gallery]
    shared_targets = gallery_ids + [fid for fid in frames if fid not in gallery_ids]

    expanded: List[Subtask] = []
    biometric_expanded = False

    for subtask in subtasks:
        if subtask.target_agent == "coder" and not subtask.target_evidence_ids:
            subtask.target_evidence_ids = [str(doc.id) for doc in documents]
            expanded.append(subtask)
            continue

        if subtask.target_agent != "biometric":
            expanded.append(subtask)
            continue

        if biometric_expanded:
            continue
        biometric_expanded = True

        if not probes:
            subtask.context_hints = list(subtask.context_hints or []) + [
                "no_suspect_photos",
            ]
            expanded.append(subtask)
            continue

        for probe in probes:
            probe_id = str(probe.id)
            targets = [tid for tid in shared_targets if tid != probe_id]
            clone = subtask.model_copy(deep=True)
            clone.id = str(uuid.uuid4())
            clone.reference_image_id = probe_id
            clone.target_evidence_ids = targets
            clone.what = f"match {probe.original_filename} against scene images/frames"
            clone.context_hints = list(clone.context_hints or []) + [
                f"suspect={probe.original_filename}",
                f"reference_image_id={probe_id}",
                f"targets={len(targets)}",
            ]
            expanded.append(clone)

    return expanded
