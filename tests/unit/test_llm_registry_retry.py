"""Unit tests for LLM capability registry and bounded transient retry logic."""

from __future__ import annotations

import pytest

from tracewise.core.errors import ProviderError
from tracewise.llm.registry import (
    DEFAULT_MODELS,
    SUPPORTED_PROVIDERS,
    default_model_for_provider,
    get_provider_capability,
    list_provider_capabilities,
    require_sdk_installed,
)
from tracewise.llm.retry import RetryPolicy, TransientProviderError, execute_with_retry


@pytest.mark.unit
def test_provider_capability_registry_and_missing_sdk_fail_closed() -> None:
    for provider in SUPPORTED_PROVIDERS:
        default_model = default_model_for_provider(provider)
        assert default_model == DEFAULT_MODELS[provider]
        cap = get_provider_capability(provider, default_model)
        assert cap is not None
        assert cap.supports_structured_outputs is True
        assert list_provider_capabilities(provider)

    # Base .venv has no optional provider SDKs installed.
    with pytest.raises(ProviderError):
        require_sdk_installed("openai")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_execute_with_retry_retries_429_and_never_retries_read_timeout() -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    attempts = 0

    async def flaky_429() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TransientProviderError("rate limited", status_code=429)
        return "ok"

    result, count = await execute_with_retry(
        flaky_429,
        policy=RetryPolicy(max_attempts=3, base_delay_seconds=0.1, max_delay_seconds=1.0),
        sleep_fn=fake_sleep,
    )
    assert result == "ok"
    assert count == 3
    assert sleeps == [0.1, 0.2]

    read_attempts = 0

    async def ambiguous_timeout() -> str:
        nonlocal read_attempts
        read_attempts += 1
        raise TransientProviderError("read timed out", is_read_timeout=True)

    with pytest.raises(TransientProviderError):
        await execute_with_retry(ambiguous_timeout, sleep_fn=fake_sleep)
    assert read_attempts == 1
