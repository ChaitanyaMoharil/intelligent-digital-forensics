"""Video evidence parser / frame extraction entry.

Existing Celery implementation: app.agents.video_processor.process_video
Intelligence-layer frame work: app.agents.video_intelligence_agent.frame_extractor
"""


def parse_video(file_path: str) -> dict:
    raise NotImplementedError(
        "Use process_video Celery task for now; refine this parser later"
    )
