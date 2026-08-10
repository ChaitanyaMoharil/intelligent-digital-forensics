"""Standalone manual verification for the Biometric Agent — real InsightFace,
real MinIO/Postgres, no Chat Manager/TTA/Router required (those aren't built
yet). Uploads two local photos as evidence and runs BiometricAgent for real.

Usage (from backend/, with the docker-compose infra up and .env loaded):

    python ../scripts/manual_biometric_test.py \
        --reference /Users/shreyanew/Downloads/biometric_test/suspect.jpeg \
        --target /Users/shreyanew/Downloads/biometric_test/cctv1.jpeg \
        [--target /Users/shreyanew/Downloads/biometric_test/cctv2.jpeg ...] \
        [--case-id <existing case uuid>]

If --case-id is omitted, a throwaway case + investigator are created.
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.db.database import SessionLocal  # noqa: E402
from app.models.case import Case  # noqa: E402
from app.models.evidence import EvidenceFile  # noqa: E402
from app.models.investigator import Investigator  # noqa: E402
from app.core.minio_client import upload_file_to_minio  # noqa: E402
from app.contracts.subtask import Subtask  # noqa: E402
from app.agents.biometric_agent.agent import BiometricAgent  # noqa: E402


def upload_image(db, case_id: str, path: str) -> str:
    with open(path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(path)[1].lower() or ".jpg"
    minio_path = f"cases/{case_id}/image/{uuid.uuid4()}{ext}"
    content_type = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
    upload_file_to_minio(data, minio_path, content_type)

    evidence = EvidenceFile(
        case_id=case_id,
        original_filename=os.path.basename(path),
        file_type="image",
        minio_path=minio_path,
        sha256_hash=uuid.uuid4().hex + uuid.uuid4().hex,  # placeholder, not verified here
        file_size_bytes=len(data),
    )
    db.add(evidence)
    db.commit()
    db.refresh(evidence)
    return str(evidence.id)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", required=True, help="Path to suspect/reference photo")
    parser.add_argument("--target", action="append", required=True, help="Path to a target photo (repeatable)")
    parser.add_argument("--case-id", default=None, help="Existing case UUID (optional)")
    parser.add_argument("--threshold", type=float, default=None, help="Override match threshold")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.case_id:
            case_id = args.case_id
        else:
            investigator = Investigator(
                username=f"manual_test_{uuid.uuid4().hex[:8]}",
                email=f"manual_test_{uuid.uuid4().hex[:8]}@example.test",
                hashed_password="x",
                full_name="Manual Test Script",
            )
            db.add(investigator)
            db.commit()
            db.refresh(investigator)

            case = Case(
                investigator_id=investigator.id,
                case_number=f"MANUAL-{uuid.uuid4().hex[:8]}",
                title="Manual biometric test case",
            )
            db.add(case)
            db.commit()
            db.refresh(case)
            case_id = str(case.id)
            print(f"Created throwaway case: {case_id}")

        print(f"Uploading reference image: {args.reference}")
        reference_id = upload_image(db, case_id, args.reference)

        target_ids = []
        for t in args.target:
            print(f"Uploading target image: {t}")
            target_ids.append(upload_image(db, case_id, t))

        subtask = Subtask(
            id=str(uuid.uuid4()),
            case_id=case_id,
            query="Manual verification run",
            target_agent="biometric",
            reference_image_id=reference_id,
            target_evidence_ids=target_ids,
        )

        kwargs = {}
        if args.threshold is not None:
            kwargs["threshold"] = args.threshold

        agent = BiometricAgent(**kwargs)
        print("\nRunning BiometricAgent.run() — this loads the real buffalo_l model on first call...")
        findings = agent.run(subtask)

        if not findings:
            print("\nNo findings — either no face was detected in the reference "
                  "or in any target image. Check the image paths/content.")
            return

        print(f"\n{len(findings)} finding(s):\n")
        for f in findings:
            print(f"  claim:      {f.claim}")
            print(f"  confidence: {f.confidence:.3f}")
            print(f"  similarity: {f.metadata['similarity']:.3f}  (raw, not a probability)")
            print(f"  match:      {f.metadata['match']}")
            print(f"  bbox:       {f.metadata['bbox']}")
            print()

    finally:
        db.close()


if __name__ == "__main__":
    main()
