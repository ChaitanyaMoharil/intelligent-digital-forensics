import os
import uuid
import tempfile
import subprocess
from sqlalchemy.orm import Session
from app.db.database import SessionLocal
from app.models.evidence import EvidenceFile
from app.core.minio_client import minio_client, EVIDENCE_BUCKET, upload_file_to_minio
from app.core.celery_app import celery_app
import io

@celery_app.task(bind=True, max_retries=3)
def process_video(self, evidence_id: str):
    db: Session = SessionLocal()
    try:
        # Get evidence record
        evidence = db.query(EvidenceFile).filter(
            EvidenceFile.id == evidence_id
        ).first()
        if not evidence:
            return {"error": "Evidence not found"}

        # Mark as processing
        evidence.processing_status = "processing"
        db.commit()

        # Download video from MinIO to temp file
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "input_video")
            minio_client.fget_object(
                EVIDENCE_BUCKET,
                evidence.minio_path,
                video_path
            )

            # Extract frames using FFmpeg
            # Scene detection (threshold 0.4) + 0.5fps safety net
            frames_dir = os.path.join(tmpdir, "frames")
            os.makedirs(frames_dir, exist_ok=True)

            ffmpeg_cmd = [
                "ffmpeg", "-i", video_path,
                "-vf", "select=gt(scene\\,0.4),scale=iw:ih,format=yuvj420p",
                "-vsync", "vfr",
                "-q:v", "2",
                os.path.join(frames_dir, "frame_%06d.jpg"),
                "-hide_banner", "-loglevel", "error"
            ]
            subprocess.run(ffmpeg_cmd, check=True, timeout=300)

            # Get frame files
            frame_files = sorted([
                f for f in os.listdir(frames_dir)
                if f.endswith(".jpg")
            ])

            if not frame_files:
                # Fallback — extract 1 frame every 2 seconds
                ffmpeg_cmd_fallback = [
                    "ffmpeg", "-i", video_path,
                    "-vf", "fps=0.5,format=yuvj420p",
                    "-q:v", "2",
                    os.path.join(frames_dir, "frame_%06d.jpg"),
                    "-hide_banner", "-loglevel", "error"
                ]
                subprocess.run(ffmpeg_cmd_fallback, check=True, timeout=300)
                frame_files = sorted([
                    f for f in os.listdir(frames_dir)
                    if f.endswith(".jpg")
                ])

            # Get video duration for timestamp calculation
            probe_cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                video_path
            ]
            result = subprocess.run(
                probe_cmd, capture_output=True, text=True, timeout=30
            )
            duration_seconds = float(result.stdout.strip() or "0")

            frames_stored = []
            for i, frame_file in enumerate(frame_files):
                frame_path = os.path.join(frames_dir, frame_file)

                # Calculate approximate timestamp
                if len(frame_files) > 1:
                    timestamp_ms = int(
                        (i / (len(frame_files) - 1)) * duration_seconds * 1000
                    )
                else:
                    timestamp_ms = 0

                # Upload frame to MinIO
                with open(frame_path, "rb") as f:
                    frame_data = f.read()

                frame_minio_path = (
                    f"cases/{evidence.case_id}/frames/"
                    f"{evidence_id}/frame_{i:06d}.jpg"
                )
                upload_file_to_minio(
                    frame_data,
                    frame_minio_path,
                    "image/jpeg"
                )

                # Save frame to PostgreSQL
                from app.models.frame import Frame
                frame_record = Frame(
                    evidence_file_id=evidence_id,
                    frame_number=i,
                    timestamp_ms=timestamp_ms,
                    minio_path=frame_minio_path
                )
                db.add(frame_record)
                frames_stored.append({
                    "frame_number": i,
                    "timestamp_ms": timestamp_ms,
                    "minio_path": frame_minio_path
                })

            db.commit()

            # Mark frames extracted, then queue CLIP → Qdrant indexing
            evidence.processing_status = "done"
            db.commit()

            from app.agents.video_intelligence_agent.frame_indexer import index_video_frames
            index_video_frames.delay(str(evidence_id))

            return {
                "status": "success",
                "evidence_id": evidence_id,
                "frames_extracted": len(frames_stored),
                "indexing_queued": True,
            }

    except Exception as e:
        db.rollback()
        evidence = db.query(EvidenceFile).filter(
            EvidenceFile.id == evidence_id
        ).first()
        if evidence:
            evidence.processing_status = "failed"
            db.commit()
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()