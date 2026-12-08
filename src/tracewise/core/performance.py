"""Versioned performance LoadProfile and normalized LoadRunMetrics contracts."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HttpMethod = Literal["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]

LOCAL_GENERATOR_DISCLAIMER = (
    "Local load generator CPU, memory, and network capacity limit observed throughput and "
    "latency; results do not prove the maximum capacity of the target system."
)


class EndpointTarget(BaseModel):
    """Explicitly allowlisted first-party HTTP endpoint for k6 execution."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=512)
    method: HttpMethod = "GET"
    json_body: dict[str, Any] | None = None

    @field_validator("path")
    @classmethod
    def _validate_relative_path(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/") or cleaned.startswith("//"):
            raise ValueError("Endpoint path must be a relative path starting with '/'.")
        if ".." in cleaned:
            raise ValueError("Endpoint path must not contain '..'.")
        return cleaned

    @model_validator(mode="after")
    def _validate_body_constraints(self) -> EndpointTarget:
        if self.json_body is not None:
            if self.method in {"GET", "HEAD"}:
                raise ValueError(f"HTTP {self.method} endpoints must not define json_body.")
            encoded = json.dumps(self.json_body)
            if len(encoded.encode("utf-8")) > 16_384:
                raise ValueError("json_body exceeds 16 KB limit.")
        return self


class ThresholdSpec(BaseModel):
    """Performance pass/fail thresholds translated to k6 thresholds."""

    model_config = ConfigDict(extra="forbid")

    p95_ms: int = Field(default=500, ge=10, le=30_000)
    max_error_rate: float = Field(default=0.05, ge=0.0, le=1.0)


class LoadProfile(BaseModel):
    """Versioned, bounded API load-test profile."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    name: str = Field(min_length=1, max_length=120)
    target_base_url: str = Field(min_length=1, max_length=2048)
    endpoints: list[EndpointTarget] = Field(min_length=1, max_length=20)
    vus: int = Field(default=5, ge=1, le=50)
    duration_seconds: int = Field(default=10, ge=1, le=60)
    max_rps: int | None = Field(default=50, ge=1, le=200)
    thresholds: ThresholdSpec = Field(default_factory=ThresholdSpec)


class GeneratorEnvironment(BaseModel):
    """Metadata identifying the machine/container that generated load."""

    model_config = ConfigDict(extra="forbid")

    os: str
    python_version: str
    cpu_count: int = Field(ge=1)
    runtime_mode: Literal["native", "docker"]
    k6_version: str | None = None
    disclaimer: str = LOCAL_GENERATOR_DISCLAIMER


class LoadRunMetrics(BaseModel):
    """Normalized metrics parsed from a k6 --summary-export JSON output."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    profile_id: str
    target_origin: str
    vus: int = Field(ge=1)
    duration_seconds: int = Field(ge=1)
    total_requests: int = Field(ge=0)
    failed_requests: int = Field(ge=0)
    error_rate: float = Field(ge=0.0, le=1.0)
    rps: float = Field(ge=0.0)
    latency_avg_ms: float = Field(ge=0.0)
    latency_p90_ms: float = Field(ge=0.0)
    latency_p95_ms: float = Field(ge=0.0)
    latency_max_ms: float = Field(ge=0.0)
    data_sent_bytes: int = Field(ge=0)
    data_received_bytes: int = Field(ge=0)
    checks_passed: int = Field(ge=0)
    checks_failed: int = Field(ge=0)
    thresholds_passed: bool
    dropped_iterations: int = Field(default=0, ge=0)
    generator: GeneratorEnvironment
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ended_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
