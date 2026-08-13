"""Queue Celery tasks from the API without importing ML-heavy worker modules."""

from app.core.celery_app import celery_app

INDEX_VIDEO_FRAMES = (
    "app.agents.video_intelligence_agent.frame_indexer.index_video_frames"
)
INDEX_TRANSCRIPT = (
    "app.agents.vector_intelligence_agent.text_indexer.index_transcript_segments"
)
SEARCH_VIDEO = (
    "app.agents.video_intelligence_agent.video_search.search_video"
)
SEARCH_TEXT = (
    "app.agents.vector_intelligence_agent.text_search.search_text"
)
RUN_BIOMETRIC = "app.agents.biometric_agent.tasks.run_biometric"


def queue_index_video_frames(evidence_id: str):
    """Send indexing job to celery worker (torch/CLIP live there only)."""
    return celery_app.send_task(INDEX_VIDEO_FRAMES, args=[str(evidence_id)])


def queue_index_transcript(evidence_id: str):
    """Send transcript→Qdrant indexing job to celery worker."""
    return celery_app.send_task(INDEX_TRANSCRIPT, args=[str(evidence_id)])


def run_video_search(
    case_id: str,
    query: str,
    top_k: int = 10,
    use_rerank: bool = False,
    clip_recall_k: int = 50,
    final_top_k: int = 5,
    timeout: int = 600,
) -> dict:
    """Run CLIP (+ optional LLaVA) video search on celery worker."""
    async_result = celery_app.send_task(
        SEARCH_VIDEO,
        args=[str(case_id), query, top_k, use_rerank, clip_recall_k, final_top_k],
    )
    return async_result.get(timeout=timeout)


def run_text_search(
    case_id: str,
    query: str,
    top_k: int = 8,
    timeout: int = 300,
) -> dict:
    """Run transcript semantic search on celery worker."""
    async_result = celery_app.send_task(
        SEARCH_TEXT,
        args=[str(case_id), query, top_k],
    )
    return async_result.get(timeout=timeout)


def run_biometric(subtask, timeout: int = 300) -> list:
    """Run Person C InsightFace match on the celery worker."""
    from app.contracts.finding import Finding

    async_result = celery_app.send_task(
        RUN_BIOMETRIC,
        args=[subtask.model_dump(mode="json")],
    )
    raw = async_result.get(timeout=timeout) or []
    return [Finding.model_validate(item) for item in raw]
