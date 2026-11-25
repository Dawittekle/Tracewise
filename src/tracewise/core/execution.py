"""Pure-Python execution result and raw observation contracts."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tracewise.core.evidence import EvidenceArtifact, EvidenceRecord
from tracewise.core.finding import Finding

ExecutionStatus = Literal["passed", "failed", "error", "timed_out", "cancelled"]


class RawObservationEvent(BaseModel):
    """Browser runtime event observed during scenario execution."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["pageerror", "console_error", "request_failed", "http_error", "policy_blocked"]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    url: str
    message: str
    status_code: int | None = None
    method: str | None = None
    step_index: int | None = None


class ActionResult(BaseModel):
    """Outcome and timing metadata for a single executed ScenarioStep."""

    model_config = ConfigDict(extra="forbid")

    step_index: int = Field(ge=1)
    action: str
    status: Literal["passed", "failed", "error"]
    started_at: datetime
    ended_at: datetime
    duration_ms: int = Field(ge=0)
    url: str | None = None
    locator_summary: str | None = None
    value_redacted: bool = False
    error_message: str | None = None
    screenshot_path: str | None = None


class WorkerResult(BaseModel):
    """Complete execution outcome for one isolated Scenario run."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    scenario_name: str
    status: ExecutionStatus
    started_at: datetime
    ended_at: datetime
    duration_ms: int = Field(ge=0)
    action_results: list[ActionResult] = Field(default_factory=list)
    observations: list[RawObservationEvent] = Field(default_factory=list)
    trace_path: str | None = None
    failure_screenshot_path: str | None = None
    error_message: str | None = None
    environment_error: bool = False


class RunSummary(BaseModel):
    """Aggregated outcome of executing one or more Scenarios."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    base_url: str
    base_origin: str
    started_at: datetime
    ended_at: datetime
    duration_ms: int = Field(ge=0)
    status: Literal["passed", "failed", "error", "cancelled"]
    workers_used: int = Field(ge=1, le=8)
    results: list[WorkerResult] = Field(default_factory=list)
    evidence_artifacts: list[EvidenceArtifact] = Field(default_factory=list)
    evidence_records: list[EvidenceRecord] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    artifact_dir: str | None = None
