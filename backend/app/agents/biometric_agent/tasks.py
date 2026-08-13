"""Celery wrapper so InsightFace/buffalo_l stay on the worker, not FastAPI."""

from __future__ import annotations

from app.core.celery_app import celery_app
from app.contracts.subtask import Subtask
from app.agents.biometric_agent.agent import BiometricAgent


@celery_app.task(name="app.agents.biometric_agent.tasks.run_biometric")
def run_biometric_task(subtask_payload: dict) -> list:
    subtask = Subtask.model_validate(subtask_payload)
    findings = BiometricAgent().run(subtask)
    return [finding.model_dump(mode="json") for finding in findings]
