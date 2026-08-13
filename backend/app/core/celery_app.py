from celery import Celery
from app.core.config import settings

# Register all ORM tables before workers run tasks (fixes FK metadata in Celery)
import app.models  # noqa: F401

celery_app = Celery(
    "idf_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.agents.video_processor",
        "app.agents.audio_processor",
        "app.agents.video_intelligence_agent.frame_indexer",
        "app.agents.video_intelligence_agent.video_search",
        "app.agents.video_intelligence_agent.biometric_handoff",
        "app.agents.vector_intelligence_agent.text_indexer",
        "app.agents.vector_intelligence_agent.text_search",
        "app.agents.biometric_agent.tasks",
    ]
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
)