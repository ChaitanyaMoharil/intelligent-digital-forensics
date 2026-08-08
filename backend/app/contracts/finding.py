"""Contract B — every agent must return List[Finding]. [Shared — do not redefine elsewhere]"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class Finding(BaseModel):
    """One evidence-backed claim produced by an agent."""

    id: str
    case_id: str
    subtask_id: str
    agent_name: str
    claim: str = Field(..., description="Human-readable finding statement")
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_evidence_ids: List[str] = Field(default_factory=list)
    timestamp_ms: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
