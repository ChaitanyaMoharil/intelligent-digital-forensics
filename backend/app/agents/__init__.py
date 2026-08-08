"""Intelligence agents package.

Ingestion Celery tasks (process_video / process_audio) currently also live here
for backward compatibility — prefer importing from app.ingestion.celery_tasks.
"""

from app.agents.base_agent import BaseAgent

__all__ = ["BaseAgent"]
