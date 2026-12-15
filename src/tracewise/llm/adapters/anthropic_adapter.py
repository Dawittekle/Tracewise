"""Anthropic Messages API adapter (`max_retries=0`, `output_config` JSON Schema)."""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from typing import Any

from tracewise.core.ai import ProviderId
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


def _extract_text_blocks(response: Any) -> str:
    content = getattr(response, "content", None)
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if getattr(block, "type", None) == "text":
            text = getattr(block, "text", None)
            if isinstance(text, str):
                parts.append(text)
    return "".join(parts)


def _extract_usage_fields(
    response: Any,
) -> tuple[
    int | None,
    int | None,
    int | None,
    int | None,
    dict[str, int | str],
]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None, None, None, None, {}

    input_tokens = getattr(usage, "input_tokens", None)
    cache_read = getattr(usage, "cache_read_input_tokens", None)
    cache_write = getattr(usage, "cache_creation_input_tokens", None)
    output_tokens = getattr(usage, "output_tokens", None)

    native: dict[str, int | str] = {}
    if isinstance(input_tokens, int):
        native["input_tokens"] = input_tokens
    if isinstance(cache_read, int):
        native["cache_read_input_tokens"] = cache_read
    if isinstance(cache_write, int):
        native["cache_creation_input_tokens"] = cache_write
    if isinstance(output_tokens, int):
        native["output_tokens"] = output_tokens

    return (
        input_tokens if isinstance(input_tokens, int) else None,
        cache_read if isinstance(cache_read, int) else None,
        cache_write if isinstance(cache_write, int) else None,
        output_tokens if isinstance(output_tokens, int) else None,
        native,
    )


class AnthropicAdapter:
    """Stateless Anthropic Messages API adapter (`max_retries=0`, structured output)."""

    provider_id: ProviderId = "anthropic"

    def __init__(
        self,
        *,
        client_factory: Callable[..., Any] | None = None,
        anthropic_module: Any | None = None,
    ) -> None:
        self._client_factory = client_factory
        self._anthropic_module = anthropic_module

    def _load_sdk(self) -> Any:
        if self._anthropic_module is not None:
            return self._anthropic_module
        require_sdk_installed("anthropic")
        return importlib.import_module("anthropic")

    def _build_client(self, *, api_key: str, timeout_seconds: float) -> Any:
        if self._client_factory is not None:
            return self._client_factory(
                api_key=api_key,
                max_retries=0,
                timeout=timeout_seconds,
            )
        sdk = self._load_sdk()
        return sdk.AsyncAnthropic(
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
                "Anthropic request timed out; upstream billing status is ambiguous. "
                f"Details: {safe_msg}",
                is_read_timeout=True,
            )
        if exc_name in {"AuthenticationError", "PermissionDeniedError"} or status_code in {
            401,
            403,
        }:
            return ProviderError(
                f"Anthropic authentication failed: {safe_msg}",
                code="auth_error",
                hint=(
                    "Verify ANTHROPIC_API_KEY or update your stored credential via "
                    "`tracewise ai auth add anthropic`."
                ),
            )
        if exc_name == "RateLimitError" or status_code == 429:
            return TransientProviderError(
                f"Anthropic rate limit (429): {safe_msg}",
                status_code=429,
                retry_after_seconds=_parse_retry_after(exc),
            )
        if status_code in {502, 503, 504, 529}:
            return TransientProviderError(
                f"Anthropic transient server error ({status_code}): {safe_msg}",
                status_code=status_code,
                retry_after_seconds=_parse_retry_after(exc),
            )
        if exc_name == "APIConnectionError":
            return TransientProviderError(
                f"Anthropic connection failed before response: {safe_msg}",
                is_connect_error=True,
            )
        return ProviderError(
            f"Anthropic request failed: {safe_msg}",
            code="provider_error",
        )

    async def count_input_tokens(self, request: ProviderRequest, *, api_key: str) -> int | None:
        """Call Anthropic's free `messages.count_tokens` endpoint for pre-flight budgeting."""
        client = self._build_client(api_key=api_key, timeout_seconds=request.timeout_seconds)
        try:
            res = await client.messages.count_tokens(
                model=request.model_id,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_prompt}],
            )
        except Exception as exc:
            raise self._map_sdk_exception(exc) from exc
        count = getattr(res, "input_tokens", None)
        return count if isinstance(count, int) else None

    async def generate_structured_plan(
        self,
        request: ProviderRequest,
        *,
        api_key: str,
    ) -> ProviderResponse:
        """Call Anthropic `messages.create` with `output_config` JSON Schema."""
        client = self._build_client(api_key=api_key, timeout_seconds=request.timeout_seconds)
        try:
            response = await client.messages.create(
                model=request.model_id,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_prompt}],
                max_tokens=request.max_output_tokens,
                temperature=request.temperature,
                output_config={
                    "format": {
                        "type": "json_schema",
                        "schema": request.json_schema,
                    }
                },
            )
        except ProviderError:
            raise
        except Exception as exc:
            raise self._map_sdk_exception(exc) from exc

        (
            input_tokens,
            cached_input_tokens,
            cache_write_tokens,
            output_tokens,
            native_usage,
        ) = _extract_usage_fields(response)

        provider_request_id = getattr(response, "id", None) or getattr(
            response, "_request_id", None
        )
        stop_reason = str(getattr(response, "stop_reason", "") or "")
        truncated = stop_reason == "max_tokens"
        refusal_message = (
            "Anthropic refused the request due to safety policy."
            if stop_reason == "refusal"
            else None
        )
        raw_text = _extract_text_blocks(response)

        parsed_payload: dict[str, Any] | None = None
        if refusal_message is None and not truncated and raw_text.strip():
            try:
                loaded = json.loads(raw_text)
                if isinstance(loaded, dict):
                    parsed_payload = loaded
            except json.JSONDecodeError:
                parsed_payload = None

        return ProviderResponse(
            provider="anthropic",
            model_id=request.model_id,
            raw_text=raw_text,
            parsed_payload=parsed_payload,
            provider_request_id=str(provider_request_id) if provider_request_id else None,
            input_tokens=input_tokens,
            cached_input_tokens=cached_input_tokens,
            cache_write_tokens=cache_write_tokens,
            output_tokens=output_tokens,
            native_usage_summary=native_usage,
            truncated=truncated,
            refusal_message=refusal_message,
        )


__all__ = ["AnthropicAdapter"]
