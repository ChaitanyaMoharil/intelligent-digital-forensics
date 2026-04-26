from minio import Minio
from app.core.config import settings
import urllib3

# suppress insecure request warnings for local dev
urllib3.disable_warnings()

minio_client = Minio(
    settings.MINIO_URL.replace("http://", "").replace("https://", ""),
    access_key=settings.MINIO_ROOT_USER,
    secret_key=settings.MINIO_ROOT_PASSWORD,
    secure=False
)

EVIDENCE_BUCKET = "idf-evidence"

def ensure_bucket_exists():
    if not minio_client.bucket_exists(EVIDENCE_BUCKET):
        minio_client.make_bucket(EVIDENCE_BUCKET)

def upload_file_to_minio(
    file_data: bytes,
    minio_path: str,
    content_type: str
) -> str:
    ensure_bucket_exists()
    import io
    minio_client.put_object(
        EVIDENCE_BUCKET,
        minio_path,
        io.BytesIO(file_data),
        length=len(file_data),
        content_type=content_type
    )
    return f"{EVIDENCE_BUCKET}/{minio_path}"

def get_file_url(minio_path: str, expires_hours: int = 1) -> str:
    from datetime import timedelta
    return minio_client.presigned_get_object(
        EVIDENCE_BUCKET,
        minio_path,
        expires=timedelta(hours=expires_hours)
    )