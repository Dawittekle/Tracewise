"""Google Gemini (`google-genai`) async stateless `generate_content` adapter."""

from __future__ import annotations

import contextlib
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

_REFUSAL_FINISH_REASONS = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
    }
)


def _normalize_finish_reason(raw: Any) -> str:
    if raw is None:
        return ""
    name = getattr(raw, "name", None)
    if isinstance(name, str):
        return name.upper()
    text = str(raw).upper()
    if "." in text:
        return text.rsplit(".", 1)[-1]
    return text


def _extract_usage_fields(
    response: Any,
) -> tuple[
    int | None,
    int | None,
    int | None,
    int | None,
    int | None,
    int | None,
    dict[str, int | str],
]:
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return None, None, None, None, None, None, {}

    prompt_tokens = getattr(usage, "prompt_token_count", None)
    cached_tokens = getattr(usage, "cached_content_token_count", None)
    candidates_tokens = getattr(usage, "candidates_token_count", None)
    thoughts_tokens = getattr(usage, "thoughts_token_count", None)
    tool_tokens = getattr(usage, "tool_use_prompt_token_count", None)
    total_tokens = getattr(usage, "total_token_count", None)

    native: dict[str, int | str] = {}
    for field_name, val in (
        ("prompt_token_count", prompt_tokens),
        ("cached_content_token_count", cached_tokens),
        ("candidates_token_count", candidates_tokens),
        ("thoughts_token_count", thoughts_tokens),
        ("tool_use_prompt_token_count", tool_tokens),
        ("total_token_count", total_tokens),
    ):
        if isinstance(val, int):
            native[field_name] = val

    return (
        prompt_tokens if isinstance(prompt_tokens, int) else None,
        cached_tokens if isinstance(cached_tokens, int) else None,
        candidates_tokens if isinstance(candidates_tokens, int) else None,
        thoughts_tokens if isinstance(thoughts_tokens, int) else None,
        tool_tokens if isinstance(tool_tokens, int) else None,
        total_tokens if isinstance(total_tokens, int) else None,
        native,
    )


class GeminiAdapter:
    """Stateless Google Gemini adapter (`client.aio.models.generate_content`)."""

    provider_id: ProviderId = "gemini"

    def __init__(
        self,
        *,
        client_factory: Callable[..., Any] | None = None,
        genai_module: Any | None = None,
        types_module: Any | None = None,
    ) -> None:
        self._client_factory = client_factory
        self._genai_module = genai_module
        self._types_module = types_module

    def _load_sdk(self) -> tuple[Any, Any]:
        if self._genai_module is not None and self._types_module is not None:
            return self._genai_module, self._types_module
        require_sdk_installed("gemini")
        genai = importlib.import_module("google.genai")
        types = importlib.import_module("google.genai.types")
        return genai, types

    def _build_client(self, *, api_key: str) -> tuple[Any, Any]:
        if self._client_factory is not None:
            types = self._types_module
            if types is None:
                from types import SimpleNamespace

                types = SimpleNamespace(GenerateContentConfig=lambda **kwargs: kwargs)
            return self._client_factory(api_key=api_key), types
        genai, types = self._load_sdk()
        return genai.Client(api_key=api_key), types

    def _map_sdk_exception(self, exc: Exception) -> ProviderError:
        exc_name = type(exc).__name__
        status_code = getattr(exc, "code", None)
        if not isinstance(status_code, int):
            status_code = getattr(exc, "status_code", None)
        safe_msg = redact_text(str(exc))

        if "Timeout" in exc_name or isinstance(exc, TimeoutError):
            return TransientProviderError(
                "Gemini request timed out; upstream billing status is ambiguous. "
                f"Details: {safe_msg}",
                is_read_timeout=True,
            )
        if status_code in {401, 403}:
            return ProviderError(
                f"Gemini authentication/authorization failed: {safe_msg}",
                code="auth_error",
                hint=(
                    "Verify GEMINI_API_KEY uses a restricted Gemini Auth Key "
                    "(unrestricted legacy keys are rejected)."
                ),
            )
        if status_code == 429:
            return TransientProviderError(
                f"Gemini rate limit (429): {safe_msg}",
                status_code=429,
            )
        if status_code in {502, 503, 504}:
            return TransientProviderError(
                f"Gemini transient server error ({status_code}): {safe_msg}",
                status_code=status_code,
            )
        if "Connect" in exc_name:
            return TransientProviderError(
                f"Gemini connection failed before response: {safe_msg}",
                is_connect_error=True,
            )
        return ProviderError(
            f"Gemini request failed: {safe_msg}",
            code="provider_error",
        )

    async def generate_structured_plan(
        self,
        request: ProviderRequest,
        *,
        api_key: str,
    ) -> ProviderResponse:
        """Call stateless `client.aio.models.generate_content` with JSON Schema."""
        client, types = self._build_client(api_key=api_key)
        config = types.GenerateContentConfig(
            system_instruction=request.system_prompt,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=request.json_schema,
        )

        aio_target = client.aio
        cm = aio_target if hasattr(aio_target, "__aenter__") else contextlib.nullcontext(aio_target)
        try:
            async with cm as aclient:
                response = await aclient.models.generate_content(
                    model=request.model_id,
                    contents=request.user_prompt,
                    config=config,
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
            tool_tokens,
            total_tokens,
            native_usage,
        ) = _extract_usage_fields(response)

        provider_request_id = getattr(response, "response_id", None) or getattr(
            response, "id", None
        )

        candidates = getattr(response, "candidates", None) or []
        finish_reason = (
            _normalize_finish_reason(getattr(candidates[0], "finish_reason", None))
            if candidates
            else ""
        )
        truncated = finish_reason == "MAX_TOKENS"
        refusal_message = (
            f"Gemini blocked response ({finish_reason})."
            if finish_reason in _REFUSAL_FINISH_REASONS
            else None
        )

        raw_text = str(getattr(response, "text", "") or "")
        parsed_payload: dict[str, Any] | None = None
        if refusal_message is None and not truncated and raw_text.strip():
            try:
                loaded = json.loads(raw_text)
                if isinstance(loaded, dict):
                    parsed_payload = loaded
            except json.JSONDecodeError:
                parsed_payload = None

        return ProviderResponse(
            provider="gemini",
            model_id=request.model_id,
            raw_text=raw_text,
            parsed_payload=parsed_payload,
            provider_request_id=str(provider_request_id) if provider_request_id else None,
            input_tokens=input_tokens,
            cached_input_tokens=cached_input_tokens,
            output_tokens=output_tokens,
            reasoning_tokens=reasoning_tokens,
            tool_tokens=tool_tokens,
            provider_total_tokens=total_tokens,
            native_usage_summary=native_usage,
            truncated=truncated,
            refusal_message=refusal_message,
        )


__all__ = ["GeminiAdapter"]
