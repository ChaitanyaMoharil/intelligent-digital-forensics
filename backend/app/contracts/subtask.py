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
