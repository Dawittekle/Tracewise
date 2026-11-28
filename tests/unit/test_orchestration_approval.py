"""Unit tests for approval gates, worker/scenario bounds, and cancellation."""

import asyncio
from datetime import UTC, datetime

import pytest

from tracewise.core.errors import ExecutionError, ValidationError
from tracewise.core.execution import WorkerResult
from tracewise.core.scenario import NavigateStep, Scenario
from tracewise.core.target_policy import TargetScope
from tracewise.orchestration.approval import enforce_approval, requires_run_approval
from tracewise.orchestration.runner import execute_scenarios


def _sample_scenario(sc_id: str, risk: str = "low") -> Scenario:
    return Scenario(
        id=sc_id,
        name=f"Scenario {sc_id}",
        risk=risk,  # type: ignore[arg-type]
        steps=[NavigateStep(action="navigate", target="/")],
    )


@pytest.mark.unit
def test_approval_gate_requires_confirmation_for_medium_risk() -> None:
    scope = TargetScope.from_base_url("http://127.0.0.1:8000")
    low = _sample_scenario("SC-LOW", "low")
    med = _sample_scenario("SC-MED", "medium")

    assert requires_run_approval([low]) == []
    assert [s.id for s in requires_run_approval([low, med])] == ["SC-MED"]

    # Non-interactive refusal
    with pytest.raises(ExecutionError, match="Approval required"):
        enforce_approval(
            [low, med],
            approve_risky=False,
            scope=scope,
            interactive_confirm=lambda _p: False,
        )

    # Interactive confirmation accepted
    enforce_approval(
        [low, med],
        approve_risky=False,
        scope=scope,
        interactive_confirm=lambda _p: True,
    )

    # Explicit --approve-risky flag bypasses prompt
    enforce_approval([low, med], approve_risky=True, scope=scope)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_runner_bounds_and_cancellation() -> None:
    scope = TargetScope.from_base_url("http://127.0.0.1:8000")
    scenarios = [_sample_scenario("SC-1"), _sample_scenario("SC-2")]

    with pytest.raises(ValidationError, match="max_scenarios"):
        await execute_scenarios(
            scenarios,
            base_url="http://127.0.0.1:8000",
            scope=scope,
            max_scenarios=1,
            runner_fn=None,
        )

    with pytest.raises(ValidationError, match="workers"):
        await execute_scenarios(
            scenarios,
            base_url="http://127.0.0.1:8000",
            scope=scope,
            workers=9,
        )

    async def _fake_runner(sc: Scenario, **_kwargs: object) -> WorkerResult:
        now = datetime.now(UTC)
        return WorkerResult(
            scenario_id=sc.id,
            scenario_name=sc.name,
            status="passed",
            started_at=now,
            ended_at=now,
            duration_ms=5,
        )

    summary = await execute_scenarios(
        scenarios,
        base_url="http://127.0.0.1:8000",
        scope=scope,
        workers=2,
        runner_fn=_fake_runner,
    )
    assert summary.status == "passed"
    assert summary.workers_used == 2
    assert [r.scenario_id for r in summary.results] == ["SC-1", "SC-2"]

    async def _slow_runner(sc: Scenario, **_kwargs: object) -> WorkerResult:
        await asyncio.sleep(5)
        return await _fake_runner(sc)

    task = asyncio.create_task(
        execute_scenarios(
            scenarios,
            base_url="http://127.0.0.1:8000",
            scope=scope,
            workers=2,
            runner_fn=_slow_runner,
        )
    )
    await asyncio.sleep(0.05)
    task.cancel()
    cancelled_summary = await task
    assert cancelled_summary.status == "cancelled"
