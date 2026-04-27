from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "idf_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.rag.tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
)