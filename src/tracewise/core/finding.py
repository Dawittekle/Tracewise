"""Versioned Finding data contracts with separated status, severity, and confidence."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

FindingStatus = Literal["confirmed", "suspected", "recommendation"]
FindingSeverity = Literal["critical", "high", "medium", "low", "informational"]
FindingConfidence = Literal["high", "medium", "low"]


class Finding(BaseModel):
    """Evidence-backed, deduplicated issue or recommendation."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    id: str
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    title: str
    category: str
    route: str
    scenario_ids: list[str] = Field(default_factory=list)
    status: FindingStatus
    severity: FindingSeverity
    confidence: FindingConfidence
    description: str
    reproduction_steps: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    occurrence_count: int = Field(default=1, ge=1)
    environment: dict[str, str] = Field(default_factory=dict)
    suggested_next_action: str = ""

    @model_validator(mode="after")
    def _require_evidence_for_confirmed(self) -> "Finding":
        if self.status == "confirmed" and not self.evidence_ids:
            raise ValueError("Confirmed findings must reference at least one evidence_id.")
        return self
