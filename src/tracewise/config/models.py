"""Pydantic configuration models and safety bounds for Tracewise."""

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_http_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("URL scheme must be 'http' or 'https'.")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Embedded credentials in URLs are not allowed.")
    return value.strip()


class ProjectConfig(BaseModel):
    """Basic project metadata for local runs and reports."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="sample-web-app", min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class TargetConfig(BaseModel):
    """Authorized target application scope."""

    model_config = ConfigDict(extra="forbid")

    base_url: str | None = Field(default=None)
    allowed_origins: list[str] = Field(default_factory=list)
    environment: Literal["local", "staging", "custom"] = "local"
    allow_private_networks: bool = False

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_http_url(value)

    @field_validator("allowed_origins")
    @classmethod
    def validate_allowed_origins(cls, values: list[str]) -> list[str]:
        return [_validate_http_url(item) for item in values]


class DiscoveryConfig(BaseModel):
    """Bounded read-only application discovery settings."""

    model_config = ConfigDict(extra="forbid")

    max_routes: int = Field(default=30, ge=1, le=200)
    max_depth: int = Field(default=4, ge=1, le=10)
    max_navigations: int = Field(default=50, ge=1, le=300)
    same_origin_only: bool = True
    request_timeout_ms: int = Field(default=15_000, ge=1_000, le=60_000)


class ExecutionConfig(BaseModel):
    """Bounded Playwright scenario execution settings."""

    model_config = ConfigDict(extra="forbid")

    browser: Literal["chromium"] = "chromium"
    headless: bool = True
    workers: int = Field(default=1, ge=1, le=8)
    max_scenarios: int = Field(default=10, ge=1, le=20)
    max_actions_per_scenario: int = Field(default=30, ge=1, le=50)
    action_timeout_ms: int = Field(default=15_000, ge=1_000, le=60_000)
    scenario_timeout_seconds: int = Field(default=180, ge=5, le=600)


class PerformanceConfig(BaseModel):
    """Bounded Grafana k6 API performance settings."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    default_vus: int = Field(default=5, ge=1, le=50)
    max_vus: int = Field(default=50, ge=1, le=50)
    max_duration_seconds: int = Field(default=60, ge=1, le=60)
    require_confirmation: bool = True


class ReportConfig(BaseModel):
    """Offline reporting and artifact retention settings."""

    model_config = ConfigDict(extra="forbid")

    formats: list[Literal["html", "json", "markdown"]] = Field(
        default_factory=lambda: ["html", "json", "markdown"]
    )
    include_screenshots: bool = True
    include_traces: bool = True
    retention_runs: int = Field(default=20, ge=1, le=200)


class AIConfig(BaseModel):
    """Bounded optional BYOK AI scenario planning settings (no secrets allowed)."""

    model_config = ConfigDict(extra="forbid")

    default_provider: Literal["openai", "anthropic", "gemini"] | None = None
    default_model: str | None = Field(default=None, max_length=128)
    max_input_tokens_per_request: int = Field(default=32_000, ge=1_000, le=128_000)
    max_output_tokens_per_request: int = Field(default=4_096, ge=256, le=16_384)
    max_requests_per_plan: int = Field(default=1, ge=1, le=5)
    max_estimated_usd_per_plan: float = Field(default=0.50, ge=0.01, le=5.00)
    retention_plans: int = Field(default=20, ge=1, le=200)


class TracewiseConfig(BaseModel):
    """Root versioned Tracewise configuration."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    target: TargetConfig = Field(default_factory=TargetConfig)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)
    report: ReportConfig = Field(default_factory=ReportConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
