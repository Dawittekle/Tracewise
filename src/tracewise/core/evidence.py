"""Versioned EvidenceArtifact and EvidenceRecord data contracts."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ArtifactKind = Literal["screenshot", "trace", "http_log", "console_log", "perf_summary"]


class EvidenceArtifact(BaseModel):
    """Reference and integrity metadata for a persisted artifact file."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    id: str
    kind: ArtifactKind
    relative_path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    byte_size: int = Field(ge=0)
    redacted: bool = False
    may_contain_visible_pii: bool = False


class EvidenceRecord(BaseModel):
    """Sanitized, traceable observation or failure record linked to artifacts."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    id: str
    run_id: str
    scenario_id: str
    step_index: int | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    kind: str
    url: str | None = None
    detail: str
    artifact_ids: list[str] = Field(default_factory=list)
    redacted: bool = True
