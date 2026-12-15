"""Bounded retry helper for transient provider errors (429/503/connect).

Ambiguous read timeouts are explicitly NOT retried automatically so a billed
provider request is never duplicated silently.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from tracewise.core.errors import ProviderError

RETRYABLE_HTTP_STATUS_CODES: frozenset[int] = frozenset({429, 502, 503, 504, 529})


class TransientProviderError(ProviderError):
    """Retryable transient error raised by a provider adapter."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        is_connect_error: bool = False,
        is_read_timeout: bool = False,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.is_connect_error = is_connect_error
        self.is_read_timeout = is_read_timeout
        self.retry_after_seconds = retry_after_seconds

    @property
    def is_retryable(self) -> bool:
        """Never retry ambiguous read timeouts; retry 429/502/503/504 or connect errors."""
        if self.is_read_timeout:
            return False
        if self.is_connect_error:
            return True
        return self.status_code in RETRYABLE_HTTP_STATUS_CODES


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Bounded exponential backoff parameters for transient provider calls."""

    max_attempts: int = 3
    base_delay_seconds: float = 0.5
    max_delay_seconds: float = 4.0

    def delay_for_attempt(self, attempt: int, *, retry_after: float | None = None) -> float:
        """Compute bounded backoff delay (1-indexed attempt)."""
        computed = min(self.max_delay_seconds, self.base_delay_seconds * (2 ** max(0, attempt - 1)))
        if retry_after is not None and retry_after > 0:
            return min(self.max_delay_seconds, max(computed, retry_after))
        return computed


async def execute_with_retry[T](
    operation: Callable[[], Awaitable[T]],
    *,
    policy: RetryPolicy | None = None,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> tuple[T, int]:
    """Run `operation` up to `policy.max_attempts` on safe-to-retry transient errors."""
    active_policy = policy or RetryPolicy()
    attempt = 0
    while True:
        attempt += 1
        try:
            result = await operation()
            return result, attempt
        except TransientProviderError as exc:
            if not exc.is_retryable or attempt >= active_policy.max_attempts:
                raise
            delay = active_policy.delay_for_attempt(attempt, retry_after=exc.retry_after_seconds)
            await sleep_fn(delay)
