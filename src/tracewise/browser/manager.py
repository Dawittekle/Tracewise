"""Playwright browser lifecycle and isolated single-scenario execution."""

from __future__ import annotations

import asyncio
import contextlib
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from playwright.async_api import Browser, async_playwright

from tracewise.browser.actions import execute_step
from tracewise.browser.listeners import ObservationCollector
from tracewise.browser.route_guard import install_policy_route_guard
from tracewise.core.execution import ActionResult, ExecutionStatus, WorkerResult
from tracewise.core.scenario import Scenario
from tracewise.core.target_policy import TargetScope
from tracewise.credentials.subprocess_env import build_sanitized_subprocess_env

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, Page

_ENV_ERROR_MARKERS = (
    "ERR_CONNECTION_REFUSED",
    "ERR_NAME_NOT_RESOLVED",
    "ERR_CONNECTION_RESET",
    "ERR_INTERNET_DISCONNECTED",
)


def _looks_like_env_error(message: str | None) -> bool:
    if not message:
        return False
    return any(marker in message for marker in _ENV_ERROR_MARKERS)


async def _execute_in_context(
    context: BrowserContext,
    scenario: Scenario,
    *,
    base_url: str,
    scope: TargetScope,
    action_timeout_ms: int,
    screenshot_dir: Path | None,
    collector: ObservationCollector,
) -> tuple[ExecutionStatus, list[ActionResult], Page, str | None]:
    page = await context.new_page()
    collector.attach(page)

    action_results: list[ActionResult] = []
    final_status: ExecutionStatus = "passed"
    error_message: str | None = None

    for idx, step in enumerate(scenario.steps, start=1):
        collector.current_step_index = idx
        result = await execute_step(
            page,
            step,
            step_index=idx,
            scope=scope,
            base_url=base_url,
            action_timeout_ms=action_timeout_ms,
            screenshot_dir=screenshot_dir,
            scenario_id=scenario.id,
        )
        action_results.append(result)
        if result.status == "failed":
            final_status = "failed"
            error_message = result.error_message
            break
        if result.status == "error":
            final_status = "error"
            error_message = result.error_message
            break

    with contextlib.suppress(Exception):
        await page.wait_for_load_state("networkidle", timeout=500)

    return final_status, action_results, page, error_message


async def run_single_scenario(
    scenario: Scenario,
    *,
    base_url: str,
    scope: TargetScope,
    action_timeout_ms: int = 15_000,
    scenario_timeout_seconds: int = 180,
    headless: bool = True,
    artifact_dir: Path | None = None,
    include_screenshots: bool = True,
    include_traces: bool = True,
    browser: Browser | None = None,
) -> WorkerResult:
    """Execute one Scenario in an isolated BrowserContext with guaranteed cleanup."""
    started_at = datetime.now(UTC)
    t0 = time.monotonic()

    screenshot_dir = (artifact_dir / "screenshots") if artifact_dir else None
    trace_dir = (artifact_dir / "traces") if artifact_dir else None
    trace_path: str | None = None
    failure_screenshot_path: str | None = None

    collector = ObservationCollector(scope)
    action_results: list[ActionResult] = []
    status: ExecutionStatus = "passed"
    error_message: str | None = None
    environment_error = False

    async def _run_with_browser(active_browser: Browser) -> None:
        nonlocal status, action_results, error_message, trace_path
        nonlocal failure_screenshot_path, environment_error

        context = await active_browser.new_context(storage_state=None)
        tracing_started = False
        page: Page | None = None

        try:
            await install_policy_route_guard(
                context,
                scope,
                on_blocked=lambda blocked_url, reason, _redir: collector.record_policy_block(
                    blocked_url, reason
                ),
            )

            if include_traces and trace_dir is not None:
                trace_dir.mkdir(parents=True, exist_ok=True)
                await context.tracing.start(screenshots=True, snapshots=True)
                tracing_started = True

            coro = _execute_in_context(
                context,
                scenario,
                base_url=base_url,
                scope=scope,
                action_timeout_ms=action_timeout_ms,
                screenshot_dir=screenshot_dir if include_screenshots else None,
                collector=collector,
            )
            status, action_results, page, error_message = await asyncio.wait_for(
                coro,
                timeout=float(scenario_timeout_seconds),
            )
            if status == "error" and _looks_like_env_error(error_message):
                environment_error = True

        except TimeoutError:
            status = "timed_out"
            error_message = (
                f"Scenario '{scenario.id}' exceeded {scenario_timeout_seconds}s timeout."
            )
        except asyncio.CancelledError:
            status = "cancelled"
            error_message = f"Scenario '{scenario.id}' was cancelled."
            raise
        finally:
            if (
                status in {"failed", "error", "timed_out"}
                and include_screenshots
                and screenshot_dir is not None
                and page is not None
                and not page.is_closed()
            ):
                try:
                    screenshot_dir.mkdir(parents=True, exist_ok=True)
                    fail_file = (screenshot_dir / f"{scenario.id}_failure.png").resolve()
                    await asyncio.wait_for(
                        page.screenshot(path=str(fail_file), full_page=True),
                        timeout=3.0,
                    )
                    failure_screenshot_path = str(fail_file)
                except Exception:
                    pass

            if tracing_started and trace_dir is not None:
                try:
                    trace_file = (trace_dir / f"{scenario.id}.zip").resolve()
                    await asyncio.wait_for(
                        context.tracing.stop(path=str(trace_file)),
                        timeout=5.0,
                    )
                    trace_path = str(trace_file)
                except Exception:
                    pass

            with contextlib.suppress(Exception):
                await asyncio.wait_for(context.close(), timeout=5.0)

    if browser is not None:
        await _run_with_browser(browser)
    else:
        async with async_playwright() as pw:
            owned_browser = await pw.chromium.launch(
                headless=headless,
                env=dict[str, str | float | bool](build_sanitized_subprocess_env()),
            )
            try:
                await _run_with_browser(owned_browser)
            finally:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(owned_browser.close(), timeout=5.0)

    ended_at = datetime.now(UTC)
    duration_ms = int((time.monotonic() - t0) * 1000)

    return WorkerResult(
        scenario_id=scenario.id,
        scenario_name=scenario.name,
        status=status,
        started_at=started_at,
        ended_at=ended_at,
        duration_ms=duration_ms,
        action_results=action_results,
        observations=collector.events,
        trace_path=trace_path,
        failure_screenshot_path=failure_screenshot_path,
        error_message=error_message,
        environment_error=environment_error,
    )
