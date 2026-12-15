"""First-call normalized LLMUsageRecord capture and SQLite ledger persistence."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from tracewise.core.ai import LLMRequestStatus, LLMUsageRecord
from tracewise.core.errors import ProviderError
from tracewise.llm.pricing import calculate_estimated_cost
from tracewise.llm.protocol import LLMProvider, ProviderRequest, ProviderResponse
from tracewise.llm.retry import RetryPolicy, TransientProviderError, execute_with_retry

if TYPE_CHECKING:
    from tracewise.storage.repository import RunRepository


def _classify_response_status(resp: ProviderResponse) -> LLMRequestStatus:
    if resp.refusal_message is not None:
        return "refusal"
    if resp.truncated:
        return "incomplete"
    if resp.parsed_payload is None:
        return "error"
    return "ok"


def _classify_exception(exc: ProviderError) -> tuple[LLMRequestStatus, str]:
    if isinstance(exc, TransientProviderError):
        if exc.is_read_timeout:
            return "timeout_ambiguous", "timeout_ambiguous"
        if exc.status_code == 429:
            return "rate_limited", "rate_limited"
        return "error", exc.code
    if exc.code == "auth_error":
        return "auth_error", "auth_error"
    return "error", exc.code


async def invoke_and_record_usage(
    adapter: LLMProvider,
    request: ProviderRequest,
    *,
    api_key: str,
    payload_sha256: str,
    prompt_template_version: str,
    repository: RunRepository | None = None,
    plan_id: str | None = None,
    retry_policy: RetryPolicy | None = None,
) -> tuple[ProviderResponse, LLMUsageRecord]:
    """Execute a provider call with bounded retry and persist LLMUsageRecord on every outcome."""
    started_at = datetime.now(UTC)
    t0 = time.monotonic()
    request_id = f"llm_{uuid.uuid4().hex[:16]}"
    active_policy = retry_policy or RetryPolicy()

    attempts = 0

    async def _counted_call() -> ProviderResponse:
        nonlocal attempts
        attempts += 1
        return await adapter.generate_structured_plan(request, api_key=api_key)

    try:
        response, attempt_count = await execute_with_retry(
            _counted_call,
            policy=active_policy,
        )
    except ProviderError as exc:
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        status, error_code = _classify_exception(exc)
        err_record = LLMUsageRecord(
            request_id=request_id,
            plan_id=plan_id,
            provider_request_id=None,
            started_at=started_at,
            duration_ms=duration_ms,
            provider=request.provider,
            model_id=request.model_id,
            status=status,
            attempt_count=max(1, attempts),
            error_code=error_code,
            estimated_cost_usd=None,
            cost_status="unavailable",
            prompt_template_version=prompt_template_version,
            payload_sha256=payload_sha256,
        )
        if repository is not None:
            repository.save_llm_request(err_record)
        raise

    duration_ms = max(0, int((time.monotonic() - t0) * 1000))
    status = _classify_response_status(response)
    cost = calculate_estimated_cost(
        provider=request.provider,
        model_id=request.model_id,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        cached_input_tokens=response.cached_input_tokens,
        cache_write_tokens=response.cache_write_tokens,
        reasoning_tokens=response.reasoning_tokens,
    )
    record = LLMUsageRecord(
        request_id=request_id,
        plan_id=plan_id,
        provider_request_id=response.provider_request_id,
        started_at=started_at,
        duration_ms=duration_ms,
        provider=request.provider,
        model_id=request.model_id,
        status=status,
        attempt_count=attempt_count,
        error_code=status if status != "ok" else None,
        input_tokens=response.input_tokens,
        cached_input_tokens=response.cached_input_tokens,
        cache_write_tokens=response.cache_write_tokens,
        output_tokens=response.output_tokens,
        reasoning_tokens=response.reasoning_tokens,
        tool_tokens=response.tool_tokens,
        provider_total_tokens=response.provider_total_tokens,
        native_usage_summary=response.native_usage_summary,
        estimated_cost_usd=cost.estimated_cost_usd,
        pricing_catalog_version=cost.pricing_catalog_version,
        pricing_effective_date=cost.pricing_effective_date,
        cost_status=cost.cost_status,
        prompt_template_version=prompt_template_version,
        payload_sha256=payload_sha256,
    )
    if repository is not None:
        repository.save_llm_request(record)

    return response, record
