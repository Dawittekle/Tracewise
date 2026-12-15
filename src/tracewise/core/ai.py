"""Pure-Python post-M8 AI contracts (wire schemas, draft plans, usage, and projection)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from tracewise.core.scenario import Scenario, ScenarioStep

ProviderId = Literal["openai", "anthropic", "gemini"]
BehaviorProfileId = Literal[
    "first_time_user",
    "task_focused_user",
    "impatient_user",
    "edge_case_user",
    "returning_user",
    "role_restricted_user",
]
CostStatus = Literal["estimated", "partial", "unavailable"]
LLMRequestStatus = Literal[
    "ok",
    "refusal",
    "incomplete",
    "rate_limited",
    "auth_error",
    "timeout_ambiguous",
    "error",
]


def _validate_non_negative_decimal_str(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value '{value}'.") from exc
    if parsed.is_nan() or parsed.is_infinite() or parsed < 0:
        raise ValueError("Decimal amount must be finite and non-negative.")
    return value


class SanitizedElement(BaseModel):
    """Minimized, redacted interactive element sent to an LLM planner."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["link", "button", "input", "select", "textarea", "dialog"]
    role: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=100)
    label: str | None = Field(default=None, max_length=100)
    text: str | None = Field(default=None, max_length=100)
    test_id: str | None = Field(default=None, max_length=100)
    input_type: str | None = Field(default=None, max_length=32)
    href_path: str | None = Field(default=None, max_length=256)


class SanitizedForm(BaseModel):
    """Minimized form metadata excluding all field values."""

    model_config = ConfigDict(extra="forbid")

    action_path: str | None = Field(default=None, max_length=256)
    method: str = Field(default="GET", max_length=16)
    field_names: list[str] = Field(default_factory=list, max_length=30)


class SanitizedRoute(BaseModel):
    """Minimized route summary projected from ApplicationModel."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=256)
    status_code: int | None = None
    title: str = Field(default="", max_length=120)
    headings: list[str] = Field(default_factory=list, max_length=10)
    elements: list[SanitizedElement] = Field(default_factory=list, max_length=60)
    forms: list[SanitizedForm] = Field(default_factory=list, max_length=10)


class SanitizedEndpoint(BaseModel):
    """Minimized first-party API endpoint path and observed status codes."""

    model_config = ConfigDict(extra="forbid")

    method: str = Field(min_length=1, max_length=16)
    path: str = Field(min_length=1, max_length=256)
    status_codes: list[int] = Field(default_factory=list, max_length=20)


class SanitizedAppModel(BaseModel):
    """Data-minimized outbound ApplicationModel projection for AI planning."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    project_name: str = Field(min_length=1, max_length=120)
    base_origin: str = Field(min_length=1, max_length=256)
    routes: list[SanitizedRoute] = Field(default_factory=list, max_length=50)
    observed_endpoints: list[SanitizedEndpoint] = Field(default_factory=list, max_length=50)
    excluded_routes: list[str] = Field(default_factory=list)


class ProposedScenarioItem(BaseModel):
    """Provider wire-schema scenario proposal (omits risk, approval, and dict metadata)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    name: str = Field(min_length=1, max_length=120)
    goal: str = Field(min_length=1, max_length=500)
    profile: BehaviorProfileId
    rationale: str = Field(min_length=1, max_length=500)
    preconditions: list[str] = Field(default_factory=list, max_length=10)
    steps: list[ScenarioStep] = Field(min_length=1, max_length=50)


class ProposedScenarioResponse(BaseModel):
    """Structured LLM wire response parsed before local Scenario v1 transformation."""

    model_config = ConfigDict(extra="forbid")

    assumptions: list[str] = Field(default_factory=list, max_length=20)
    coverage_notes: list[str] = Field(default_factory=list, max_length=20)
    scenarios: list[ProposedScenarioItem] = Field(default_factory=list, max_length=20)


class RejectedProposal(BaseModel):
    """Quarantined candidate scenario rejected by local validation or safety policy."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str | None = None
    name: str | None = None
    reason: str
    code: str


class CandidatePlan(BaseModel):
    """Versioned, non-executable draft plan envelope persisted in .tracewise/plans/."""

    model_config = ConfigDict(extra="forbid")

    plan_schema_version: Literal[1] = 1
    plan_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    prompt_template_version: str = Field(min_length=1, max_length=64)
    app_model_schema_version: Literal[1] = 1
    app_model_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    base_origin: str = Field(min_length=1, max_length=256)
    goal: str = Field(min_length=1, max_length=500)
    profiles: list[BehaviorProfileId] = Field(min_length=1)
    scenarios: list[Scenario] = Field(default_factory=list)
    rejected_scenarios: list[RejectedProposal] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    coverage_notes: list[str] = Field(default_factory=list)
    usage_request_ids: list[str] = Field(default_factory=list)


class PricingEntry(BaseModel):
    """Versioned USD token pricing entry for a single provider model."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    modality: Literal["text"] = "text"
    effective_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    reviewed_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    source_url: str = Field(min_length=1)
    input_per_mtok_usd: str
    output_per_mtok_usd: str
    cache_read_per_mtok_usd: str | None = None
    cache_write_per_mtok_usd: str | None = None

    @field_validator(
        "input_per_mtok_usd",
        "output_per_mtok_usd",
        "cache_read_per_mtok_usd",
        "cache_write_per_mtok_usd",
    )
    @classmethod
    def _check_rates(cls, value: str | None) -> str | None:
        return _validate_non_negative_decimal_str(value)


class ProviderCapability(BaseModel):
    """Static capability metadata for a supported provider model."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    supports_structured_outputs: bool = True
    supports_prompt_caching: bool = False
    supports_reasoning_tokens: bool = False
    max_input_tokens: int = Field(ge=1)
    max_output_tokens: int = Field(ge=1)
    deprecated: bool = False


class LLMUsageRecord(BaseModel):
    """Provider-neutral normalized token, status, and cost snapshot record."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(min_length=1, max_length=64)
    plan_id: str | None = Field(default=None, max_length=64)
    provider_request_id: str | None = Field(default=None, max_length=128)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    duration_ms: int = Field(ge=0)
    task_type: Literal["scenario_plan"] = "scenario_plan"
    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    status: LLMRequestStatus
    attempt_count: int = Field(ge=1)
    error_code: str | None = Field(default=None, max_length=64)
    input_tokens: int | None = Field(default=None, ge=0)
    cached_input_tokens: int | None = Field(default=None, ge=0)
    cache_write_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    reasoning_tokens: int | None = Field(default=None, ge=0)
    tool_tokens: int | None = Field(default=None, ge=0)
    provider_total_tokens: int | None = Field(default=None, ge=0)
    native_usage_summary: dict[str, int | str] = Field(default_factory=dict)
    estimated_cost_usd: str | None = None
    currency: Literal["USD"] = "USD"
    pricing_catalog_version: str | None = Field(default=None, max_length=64)
    pricing_effective_date: str | None = Field(default=None, max_length=32)
    cost_status: CostStatus
    prompt_template_version: str = Field(min_length=1, max_length=64)
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    plan_schema_version: Literal[1] = 1

    @field_validator("estimated_cost_usd")
    @classmethod
    def _check_cost(cls, value: str | None) -> str | None:
        return _validate_non_negative_decimal_str(value)

    @model_validator(mode="after")
    def _validate_cost_consistency(self) -> LLMUsageRecord:
        if self.cost_status == "unavailable" and self.estimated_cost_usd is not None:
            raise ValueError("estimated_cost_usd must be None when cost_status is 'unavailable'.")
        if self.cost_status in {"estimated", "partial"} and self.estimated_cost_usd is None:
            raise ValueError(
                "estimated_cost_usd is required when cost_status is 'estimated' or 'partial'."
            )
        return self
