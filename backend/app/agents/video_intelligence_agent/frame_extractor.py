"""FFmpeg + scene detection frame extraction. [Person B]

Existing ingestion Celery task: app.agents.video_processor.process_video
Move/reuse that logic here for the intelligence layer when ready.
"""


def extract_frames(video_path: str, out_dir: str) -> list:
    raise NotImplementedError("frame_extractor not implemented yet — see video_processor")
