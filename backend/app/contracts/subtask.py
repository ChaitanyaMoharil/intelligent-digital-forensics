"""Contract A — TTA output / agent input. [Shared — do not redefine elsewhere]"""

from typing import List, Optional
from pydantic import BaseModel, Field


class Subtask(BaseModel):
    """One decomposed investigative unit from the TTA (5W1H)."""

    id: str = Field(..., description="Unique subtask id")
    case_id: str
    query: str = Field(..., description="Natural-language sub-question")
    who: Optional[str] = None
    what: Optional[str] = None
    when: Optional[str] = None
    where: Optional[str] = None
    why: Optional[str] = None
    how: Optional[str] = None
    target_agent: str = Field(
        ...,
        description="Router key: video | vector | coder | biometric",
    )
    priority: int = Field(default=1, ge=1, le=5)
    context_hints: List[str] = Field(default_factory=list)

    # ── Added for Biometric Agent (backward-compatible, all optional) ──
    target_evidence_ids: List[str] = Field(
        default_factory=list,
        description=(
            "Evidence (or Frame) IDs this subtask should operate over. "
            "Used by Coder Agent (text/CSV/WhatsApp evidence) and Biometric "
            "Agent (image evidence / video frames to search for a face match)."
        ),
    )
    reference_image_id: Optional[str] = Field(
        default=None,
        description=(
            "EvidenceFile id of the investigator-supplied reference/suspect "
            "photo. Required by the Biometric Agent to build the probe "
            "embedding; unused by other agents."
        ),
    )
