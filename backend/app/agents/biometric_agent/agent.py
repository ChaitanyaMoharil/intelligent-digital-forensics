"""Biometric Agent — reference-image vs. target-evidence face matching.

Pipeline: reference image -> detect -> embed -> [target image/frame ->
detect -> embed -> cosine similarity] -> Finding, using pretrained
InsightFace buffalo_l/ArcFace only (no training).
"""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from sqlalchemy.orm import Session

from app.agents.base_agent import BaseAgent
from app.agents.biometric_agent.face_detect import detect_faces
from app.agents.biometric_agent.face_match import (
    DEFAULT_MATCH_THRESHOLD,
    match_faces,
)
from app.contracts.finding import Finding
from app.contracts.subtask import Subtask
from app.core.minio_client import EVIDENCE_BUCKET, minio_client
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.models.frame import Frame

# Evidence categories the Biometric Agent treats as still-image sources.
_IMAGE_FILE_TYPES = {"image"}


def _similarity_to_confidence(similarity: float, threshold: float) -> float:
    """Map a raw cosine similarity to a [0, 1] confidence value.

    This is a deliberate policy choice, kept separate from the raw
    similarity score (per PART 4: similarity is NOT a probability).
    threshold maps to 0.5; +/- 0.25 similarity saturates to 1.0/0.0.
    """
    delta = similarity - threshold
    confidence = 0.5 + (delta / 0.25) * 0.5
    return max(0.0, min(1.0, confidence))


class BiometricAgent(BaseAgent):
    name = "biometric"

    def __init__(self, db: Optional[Session] = None, threshold: float = DEFAULT_MATCH_THRESHOLD):
        self._external_db = db is not None
        self._db = db
        self.threshold = threshold

    # ------------------------------------------------------------------
    def run(self, subtask: Subtask) -> List[Finding]:
        db = self._db or SessionLocal()
        try:
            if not subtask.reference_image_id or not subtask.target_evidence_ids:
                logger.warning(
                    "biometric skip: missing reference_image_id or target_evidence_ids"
                )
                return []

            reference = self._get_reference_embedding(db, subtask)
            if reference is None:
                logger.warning("biometric skip: no usable face on reference image")
                return []
            reference_embedding, reference_filename = reference

            findings: List[Finding] = []
            for target_id in subtask.target_evidence_ids:
                findings.extend(
                    self._process_target(
                        db,
                        subtask,
                        target_id,
                        reference_embedding,
                        reference_filename,
                    )
                )
            return findings
        finally:
            if not self._external_db:
                db.close()

    # ------------------------------------------------------------------
    def _get_reference_embedding(self, db: Session, subtask: Subtask):
        """Download the reference/suspect image and return its face
        embedding (largest detected face), or None if unavailable."""
        evidence = self._get_evidence_file(db, subtask.case_id, subtask.reference_image_id)
        if evidence is None:
            return None

        local_path = self._download_evidence(evidence)
        if local_path is None:
            return None

        try:
            faces = detect_faces(local_path)
        except Exception:
            logger.exception("biometric: face detect failed on reference image")
            return None
        finally:
            self._cleanup(local_path)

        if not faces:
            return None

        # Largest face by bbox area is the most likely intentional subject
        # in a reference/suspect photo.
        largest = max(faces, key=lambda f: self._bbox_area(f["bbox"]))
        return largest["embedding"], evidence.original_filename

    # ------------------------------------------------------------------
    def _process_target(
        self,
        db: Session,
        subtask: Subtask,
        target_id: str,
        reference_embedding,
        reference_filename: Optional[str] = None,
    ) -> List[Finding]:
        target = self._resolve_target(db, subtask.case_id, target_id)
        if target is None:
            return []

        kind, record, local_path_source = target
        local_path = self._download_from_source(local_path_source)
        if local_path is None:
            return []

        try:
            faces = detect_faces(local_path)
        except Exception:
            return []
        finally:
            self._cleanup(local_path)

        if not faces:
            # PART 4: prefer returning findings only for detected faces.
            return []

        gallery = [{"embedding": f["embedding"], "bbox": f["bbox"], "det_score": f["det_score"]} for f in faces]
        matches = match_faces(reference_embedding, gallery, threshold=self.threshold)

        findings: List[Finding] = []
        for m in matches:
            findings.append(
                self._build_finding(
                    subtask, kind, record, target_id, m, reference_filename
                )
            )
        return findings

    # ------------------------------------------------------------------
    def _build_finding(
        self,
        subtask: Subtask,
        kind: str,
        record: Any,
        target_id: str,
        match: Dict[str, Any],
        reference_filename: Optional[str] = None,
    ) -> Finding:
        similarity = match["similarity"]
        is_match = match["is_match"]
        confidence = _similarity_to_confidence(similarity, self.threshold)

        if kind == "frame":
            source_evidence_id = str(record.evidence_file_id)
            timestamp_ms = record.timestamp_ms
            target_label = f"video frame {record.frame_number}"
        else:
            source_evidence_id = str(record.id)
            timestamp_ms = None
            target_label = f"'{record.original_filename}'"

        suspect_label = f"suspect '{reference_filename}'" if reference_filename else "the suspect photo"
        verb = "matches" if is_match else "does not clearly match"
        claim = (
            f"{target_label} {verb} {suspect_label} "
            f"(cosine {similarity:.3f}, threshold {self.threshold:.2f})."
        )

        return Finding(
            id=str(uuid.uuid4()),
            case_id=subtask.case_id,
            subtask_id=subtask.id,
            agent_name=self.name,
            claim=claim,
            confidence=confidence,
            source_evidence_ids=[source_evidence_id],
            timestamp_ms=timestamp_ms,
            metadata={
                "similarity": similarity,
                "match": is_match,
                "bbox": match.get("bbox"),
                "reference_image_id": subtask.reference_image_id,
                "reference_filename": reference_filename,
                "target_evidence_id": target_id,
                "target_kind": kind,
                "target_filename": getattr(record, "original_filename", None),
                "det_score": match.get("det_score"),
            },
        )

    # ------------------------------------------------------------------
    # Evidence / frame resolution
    # ------------------------------------------------------------------
    def _resolve_target(
        self, db: Session, case_id: str, target_id: str
    ) -> Optional[Tuple[str, Any, Any]]:
        """Resolve a target_evidence_id to either an image EvidenceFile or
        a video Frame. Returns (kind, record, download_source) or None."""
        evidence = self._get_evidence_file(db, case_id, target_id, file_types=_IMAGE_FILE_TYPES)
        if evidence is not None:
            return "evidence", evidence, evidence

        frame = self._get_frame(db, case_id, target_id)
        if frame is not None:
            return "frame", frame, frame

        return None

    def _get_evidence_file(
        self,
        db: Session,
        case_id: str,
        evidence_id: str,
        file_types: Optional[set] = None,
    ) -> Optional[EvidenceFile]:
        try:
            query = db.query(EvidenceFile).filter(
                EvidenceFile.case_id == case_id,
                EvidenceFile.id == evidence_id,
            )
            evidence = query.first()
        except Exception:
            return None
        if evidence is None:
            return None
        if file_types is not None and evidence.file_type not in file_types:
            return None
        return evidence

    def _get_frame(self, db: Session, case_id: str, frame_id: str) -> Optional[Frame]:
        try:
            frame = (
                db.query(Frame)
                .join(EvidenceFile, Frame.evidence_file_id == EvidenceFile.id)
                .filter(Frame.id == frame_id, EvidenceFile.case_id == case_id)
                .first()
            )
        except Exception:
            return None
        return frame

    # ------------------------------------------------------------------
    # MinIO download helpers
    # ------------------------------------------------------------------
    def _download_evidence(self, evidence: EvidenceFile) -> Optional[str]:
        return self._download_from_source(evidence)

    def _download_from_source(self, source: Any) -> Optional[str]:
        """source is anything with a `.minio_path` attribute (EvidenceFile
        or Frame)."""
        minio_path = getattr(source, "minio_path", None)
        if not minio_path:
            return None
        try:
            tmpdir = tempfile.mkdtemp()
            local_path = os.path.join(tmpdir, "biometric_target.jpg")
            minio_client.fget_object(EVIDENCE_BUCKET, minio_path, local_path)
            return local_path
        except Exception:
            return None

    @staticmethod
    def _cleanup(local_path: str) -> None:
        try:
            os.remove(local_path)
            os.rmdir(os.path.dirname(local_path))
        except OSError:
            pass

    @staticmethod
    def _bbox_area(bbox: List[float]) -> float:
        x1, y1, x2, y2 = bbox
        return max(0.0, x2 - x1) * max(0.0, y2 - y1)
