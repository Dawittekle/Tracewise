"""Provider-neutral LLM request/response contracts and async Protocol."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from tracewise.core.ai import ProviderId


class ProviderRequest(BaseModel):
    """Structured-output planning request passed to a provider adapter."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    system_prompt: str = Field(min_length=1)
    user_prompt: str = Field(min_length=1)
    json_schema: dict[str, Any]
    schema_name: str = Field(default="tracewise_scenario_plan", min_length=1, max_length=64)
    max_output_tokens: int = Field(default=4096, ge=256, le=65536)
    timeout_seconds: float = Field(default=60.0, gt=0.0, le=300.0)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)


class ProviderResponse(BaseModel):
    """Normalized response and usage metadata returned by a provider adapter."""

    model_config = ConfigDict(extra="forbid")

    provider: ProviderId
    model_id: str = Field(min_length=1, max_length=128)
    raw_text: str = ""
    parsed_payload: dict[str, Any] | None = None
    provider_request_id: str | None = Field(default=None, max_length=128)
    input_tokens: int | None = Field(default=None, ge=0)
    cached_input_tokens: int | None = Field(default=None, ge=0)
    cache_write_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    reasoning_tokens: int | None = Field(default=None, ge=0)
    tool_tokens: int | None = Field(default=None, ge=0)
    provider_total_tokens: int | None = Field(default=None, ge=0)
    native_usage_summary: dict[str, int | str] = Field(default_factory=dict)
    truncated: bool = False
    refusal_message: str | None = None


@runtime_checkable
class LLMProvider(Protocol):
    """Async protocol implemented by each direct provider SDK adapter."""

    provider_id: ProviderId

    async def generate_structured_plan(
        self,
        request: ProviderRequest,
        *,
        api_key: str,
    ) -> ProviderResponse:
        """Execute a single structured-output request using an explicit API key."""
        ...
