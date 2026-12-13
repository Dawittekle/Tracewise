"""Integration tests for fault recovery, cancellation, and missing optional tools."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tracewise.config.doctor import run_doctor
from tracewise.core.execution import WorkerResult
from tracewise.core.scenario import NavigateStep, Scenario
from tracewise.core.target_policy import TargetScope
from tracewise.orchestration.runner import execute_scenarios


@pytest.mark.integration
@pytest.mark.asyncio
async def test_runner_classifies_env_failure_and_handles_cancellation() -> None:
    scope = TargetScope.from_base_url("http://127.0.0.1:8000")
    sc = Scenario(id="SC-ENV", name="Down", steps=[NavigateStep(action="navigate", target="/")])

    async def _down_runner(scenario: Scenario, **_kwargs: object) -> WorkerResult:
        now = datetime.now(UTC)
        return WorkerResult(
            scenario_id=scenario.id,
            scenario_name=scenario.name,
            status="error",
            started_at=now,
            ended_at=now,
            duration_ms=5,
            environment_error=True,
            error_message="net::ERR_CONNECTION_REFUSED",
        )

    summary = await execute_scenarios(
        [sc],
        base_url="http://127.0.0.1:8000",
        scope=scope,
        runner_fn=_down_runner,
    )
    assert summary.status == "error"
    assert len(summary.findings) == 1
    assert summary.findings[0].category == "environment_error"
    assert summary.findings[0].status == "suspected"

    async def _hang_runner(scenario: Scenario, **_kwargs: object) -> WorkerResult:
        await asyncio.sleep(10)
        return await _down_runner(scenario)

    task = asyncio.create_task(
        execute_scenarios(
            [sc],
            base_url="http://127.0.0.1:8000",
            scope=scope,
            runner_fn=_hang_runner,
        )
    )
    await asyncio.sleep(0.05)
    task.cancel()
    cancelled = await task
    assert cancelled.status == "cancelled"


@pytest.mark.integration
def test_doctor_reports_missing_playwright_and_k6_gracefully(tmp_path: Path) -> None:
    report = run_doctor(
        workspace=tmp_path / ".tracewise",
        python_version=(3, 13, 9),
        playwright_probe=lambda: (False, "missing"),
        which_fn=lambda _name: None,
        is_container=False,
    )
    assert not report.has_failures
    assert report.overall_status == "warn"
