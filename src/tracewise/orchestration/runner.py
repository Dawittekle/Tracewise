"""Bounded async scenario runner with isolated contexts and cancellation cleanup."""

from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from playwright.async_api import Browser, async_playwright

from tracewise.analysis.detectors import analyze_run
from tracewise.browser.manager import run_single_scenario
from tracewise.core.errors import ValidationError
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.scenario import Scenario
from tracewise.core.target_policy import TargetScope
from tracewise.credentials.subprocess_env import build_sanitized_subprocess_env
from tracewise.evidence.store import collect_run_evidence

ScenarioRunnerFn = Callable[..., Awaitable[WorkerResult]]


def generate_run_id() -> str:
    """Generate a unique, filesystem-safe run identifier."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    suffix = uuid.uuid4().hex[:8]
    return f"run-{stamp}-{suffix}"


def _aggregate_status(
    results: list[WorkerResult],
    *,
    cancelled: bool,
) -> Literal["passed", "failed", "error", "cancelled"]:
    if cancelled:
        return "cancelled"
    if any(r.status in {"error", "timed_out"} for r in results):
        return "error"
    if any(r.status == "failed" for r in results):
        return "failed"
    return "passed"


async def execute_scenarios(
    scenarios: list[Scenario],
    *,
    base_url: str,
    scope: TargetScope,
    run_id: str | None = None,
    workers: int = 1,
    max_scenarios: int = 10,
    action_timeout_ms: int = 15_000,
    scenario_timeout_seconds: int = 180,
    headless: bool = True,
    artifact_dir: Path | None = None,
    include_screenshots: bool = True,
    include_traces: bool = True,
    runner_fn: ScenarioRunnerFn | None = None,
    on_progress: Callable[[str], None] | None = None,
) -> RunSummary:
    """Execute validated scenarios with bounded concurrency and guaranteed cleanup."""
    if not scenarios:
        raise ValidationError("At least one scenario is required for execution.")
    if len(scenarios) > max_scenarios:
        raise ValidationError(
            f"Requested {len(scenarios)} scenarios, exceeding max_scenarios ({max_scenarios}).",
            hint="Filter scenarios or raise execution.max_scenarios within ceiling 20.",
        )
    if workers < 1 or workers > 8:
        raise ValidationError(
            f"Invalid workers count {workers}; must be between 1 and 8.",
        )

    active_run_id = run_id or generate_run_id()
    started_at = datetime.now(UTC)
    t0 = time.monotonic()

    ordered_results: list[WorkerResult | None] = [None] * len(scenarios)
    cancelled = False
    execute_one = runner_fn or run_single_scenario

    completed = 0

    async def _run_indexed(
        idx: int,
        scenario: Scenario,
        sem: asyncio.Semaphore,
        browser: Browser | None,
    ) -> None:
        nonlocal completed
        async with sem:
            if on_progress is not None:
                on_progress(f"Executing scenario {idx + 1}/{len(scenarios)} ({scenario.id})…")
            res = await execute_one(
                scenario,
                base_url=base_url,
                scope=scope,
                action_timeout_ms=action_timeout_ms,
                scenario_timeout_seconds=scenario_timeout_seconds,
                headless=headless,
                artifact_dir=artifact_dir,
                include_screenshots=include_screenshots,
                include_traces=include_traces,
                browser=browser,
            )
            ordered_results[idx] = res
            completed += 1
            if on_progress is not None:
                on_progress(f"Executed {completed}/{len(scenarios)} scenario(s)…")

    sem = asyncio.Semaphore(workers)

    async def _orchestrate(browser: Browser | None) -> None:
        nonlocal cancelled
        tasks = [
            asyncio.create_task(_run_indexed(idx, sc, sem, browser))
            for idx, sc in enumerate(scenarios)
        ]
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            cancelled = True
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    if runner_fn is not None:
        await _orchestrate(None)
    else:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=headless,
                env=dict[str, str | float | bool](build_sanitized_subprocess_env()),
            )
            try:
                await _orchestrate(browser)
            finally:
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(browser.close(), timeout=5.0)

    final_results = [r for r in ordered_results if r is not None]
    ended_at = datetime.now(UTC)
    duration_ms = int((time.monotonic() - t0) * 1000)

    summary = RunSummary(
        run_id=active_run_id,
        base_url=base_url,
        base_origin=scope.base_origin,
        started_at=started_at,
        ended_at=ended_at,
        duration_ms=duration_ms,
        status=_aggregate_status(final_results, cancelled=cancelled),
        workers_used=workers,
        results=final_results,
        artifact_dir=str(artifact_dir) if artifact_dir else None,
    )
    artifacts, records = collect_run_evidence(summary, run_dir=artifact_dir)
    enriched = summary.model_copy(
        update={
            "evidence_artifacts": artifacts,
            "evidence_records": records,
        }
    )
    findings = analyze_run(enriched)
    return enriched.model_copy(update={"findings": findings})
