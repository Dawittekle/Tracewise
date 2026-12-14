"""OpenAI Responses API adapter (`store=False`, `max_retries=0`, Structured Outputs)."""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from typing import Any

from tracewise.core.ai import LLMUsageRecord, ProposedScenarioResponse, ProviderId
from tracewise.core.errors import ProviderError
from tracewise.evidence.redactor import redact_text
from tracewise.llm.protocol import ProviderRequest, ProviderResponse
from tracewise.llm.registry import require_sdk_installed
from tracewise.llm.retry import TransientProviderError


def _parse_retry_after(exc: BaseException) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        val = float(raw)
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


def _extract_refusal(response: Any) -> str | None:
    output = getattr(response, "output", None)
    if not isinstance(output, list):
        return None
    for item in output:
        content = getattr(item, "content", None)
        if not isinstance(content, list):
            continue
        for part in content:
            part_type = getattr(part, "type", None)
            if part_type == "refusal":
                refusal = getattr(part, "refusal", None) or getattr(part, "text", None)
                return str(refusal or "Model refused the request.")
            refusal_attr = getattr(part, "refusal", None)
            if isinstance(refusal_attr, str) and refusal_attr.strip():
                return refusal_attr
    return None


def _extract_usage_fields(
    response: Any,
) -> tuple[
    int | None,
    int | None,
    int | None,
    int | None,
    int | None,
    dict[str, int | str],
]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None, None, None, None, None, {}

    input_tokens = getattr(usage, "input_tokens", None)
    output_tokens = getattr(usage, "output_tokens", None)
    total_tokens = getattr(usage, "total_tokens", None)

    in_details = getattr(usage, "input_tokens_details", None)
    cached_tokens = getattr(in_details, "cached_tokens", None) if in_details is not None else None

    out_details = getattr(usage, "output_tokens_details", None)
    reasoning_tokens = (
        getattr(out_details, "reasoning_tokens", None) if out_details is not None else None
    )

    native: dict[str, int | str] = {}
    if isinstance(input_tokens, int):
        native["input_tokens"] = input_tokens
    if isinstance(cached_tokens, int):
        native["cached_tokens"] = cached_tokens
    if isinstance(output_tokens, int):
        native["output_tokens"] = output_tokens
    if isinstance(reasoning_tokens, int):
        native["reasoning_tokens"] = reasoning_tokens
    if isinstance(total_tokens, int):
        native["total_tokens"] = total_tokens

    return (
        input_tokens if isinstance(input_tokens, int) else None,
        cached_tokens if isinstance(cached_tokens, int) else None,
        output_tokens if isinstance(output_tokens, int) else None,
        reasoning_tokens if isinstance(reasoning_tokens, int) else None,
        total_tokens if isinstance(total_tokens, int) else None,
        native,
    )


class OpenAIAdapter:
    """Stateless OpenAI Responses API adapter (`store=False`, `max_retries=0`)."""

    provider_id: ProviderId = "openai"

    def __init__(
        self,
        *,
        client_factory: Callable[..., Any] | None = None,
        openai_module: Any | None = None,
    ) -> None:
        self._client_factory = client_factory
        self._openai_module = openai_module

    def _load_sdk(self) -> Any:
        if self._openai_module is not None:
            return self._openai_module
        require_sdk_installed("openai")
        return importlib.import_module("openai")

    def _build_client(self, *, api_key: str, timeout_seconds: float) -> Any:
        if self._client_factory is not None:
            return self._client_factory(
                api_key=api_key,
                max_retries=0,
                timeout=timeout_seconds,
            )
        sdk = self._load_sdk()
        return sdk.AsyncOpenAI(
            api_key=api_key,
            max_retries=0,
            timeout=timeout_seconds,
        )

    def _map_sdk_exception(self, exc: Exception) -> ProviderError:
        exc_name = type(exc).__name__
        status_code = getattr(exc, "status_code", None)
        safe_msg = redact_text(str(exc))

        if exc_name == "APITimeoutError":
            return TransientProviderError(
                "OpenAI request timed out; upstream billing status is ambiguous. "
                f"Details: {safe_msg}",
                is_read_timeout=True,
            )
        if exc_name in {"AuthenticationError", "PermissionDeniedError"} or status_code in {
            401,
            403,
        }:
            return ProviderError(
                f"OpenAI authentication failed: {safe_msg}",
                code="auth_error",
                hint=(
                    "Verify OPENAI_API_KEY or update your stored credential via "
                    "`tracewise ai auth add openai`."
                ),
            )
        if exc_name == "RateLimitError" or status_code == 429:
            return TransientProviderError(
                f"OpenAI rate limit (429): {safe_msg}",
                status_code=429,
                retry_after_seconds=_parse_retry_after(exc),
            )
        if status_code in {502, 503, 504}:
            return TransientProviderError(
                f"OpenAI transient server error ({status_code}): {safe_msg}",
                status_code=status_code,
                retry_after_seconds=_parse_retry_after(exc),
            )
        if exc_name == "APIConnectionError":
            return TransientProviderError(
                f"OpenAI connection failed before response: {safe_msg}",
                is_connect_error=True,
            )
        return ProviderError(
            f"OpenAI request failed: {safe_msg}",
            code="provider_error",
        )

    async def generate_structured_plan(
        self,
        request: ProviderRequest,
        *,
        api_key: str,
    ) -> ProviderResponse:
        """Call OpenAI `responses.parse(..., store=False)` with `max_retries=0`."""
        client = self._build_client(api_key=api_key, timeout_seconds=request.timeout_seconds)
        try:
            response = await client.responses.parse(
                model=request.model_id,
                instructions=request.system_prompt,
                input=request.user_prompt,
                text_format=ProposedScenarioResponse,
                max_output_tokens=request.max_output_tokens,
                temperature=request.temperature,
                store=False,
            )
        except ProviderError:
            raise
        except Exception as exc:
            raise self._map_sdk_exception(exc) from exc

        (
            input_tokens,
            cached_input_tokens,
            output_tokens,
            reasoning_tokens,
            total_tokens,
            native_usage,
        ) = _extract_usage_fields(response)

        provider_request_id = getattr(response, "id", None) or getattr(
            response, "_request_id", None
        )
        status = getattr(response, "status", "completed")
        truncated = status == "incomplete"
        refusal_message = _extract_refusal(response)
        raw_text = str(getattr(response, "output_text", "") or "")

        parsed_payload: dict[str, Any] | None = None
        output_parsed = getattr(response, "output_parsed", None)
        if refusal_message is None and not truncated:
            if output_parsed is not None:
                if hasattr(output_parsed, "model_dump"):
                    parsed_payload = output_parsed.model_dump(mode="json")
                elif isinstance(output_parsed, dict):
                    parsed_payload = output_parsed
            elif raw_text.strip():
                try:
                    loaded = json.loads(raw_text)
                    if isinstance(loaded, dict):
                        parsed_payload = loaded
                except json.JSONDecodeError:
                    parsed_payload = None

        return ProviderResponse(
            provider="openai",
            model_id=request.model_id,
            raw_text=raw_text,
            parsed_payload=parsed_payload,
            provider_request_id=str(provider_request_id) if provider_request_id else None,
            input_tokens=input_tokens,
            cached_input_tokens=cached_input_tokens,
            output_tokens=output_tokens,
            reasoning_tokens=reasoning_tokens,
            provider_total_tokens=total_tokens,
            native_usage_summary=native_usage,
            truncated=truncated,
            refusal_message=refusal_message,
        )


__all__ = ["LLMUsageRecord", "OpenAIAdapter"]
