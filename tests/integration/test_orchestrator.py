"""Browser integration tests for bounded concurrent orchestration and timeouts."""

import json
from pathlib import Path

import pytest
from tests.fixtures.demo_server import DemoServerHandle

from tracewise.core.target_policy import TargetScope
from tracewise.orchestration.runner import execute_scenarios
from tracewise.scenarios.validator import load_scenario_file, parse_scenario_text


@pytest.mark.browser
@pytest.mark.integration
@pytest.mark.asyncio
async def test_orchestrator_concurrent_workers_and_timeout(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    scope = TargetScope.from_base_url(demo_server.base_url)
    sc1 = load_scenario_file(Path("examples/scenarios/SC-001-browse-product.json"), scope=scope)
    sc3 = load_scenario_file(
        Path("examples/scenarios/SC-003-broken-page-detection.json"), scope=scope
    )

    summary = await execute_scenarios(
        [sc1, sc3],
        base_url=demo_server.base_url,
        scope=scope,
        workers=2,
        artifact_dir=tmp_path / "run",
    )
    assert summary.status == "passed"
    assert [r.scenario_id for r in summary.results] == ["SC-001", "SC-003"]

    slow = parse_scenario_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "SC-TIMEOUT",
                "name": "Scenario timeout",
                "steps": [
                    {"action": "navigate", "target": "/api/slow?delay_ms=1500"},
                ],
            }
        )
    )
    timed_out = await execute_scenarios(
        [slow],
        base_url=demo_server.base_url,
        scope=scope,
        scenario_timeout_seconds=1,
        artifact_dir=tmp_path / "timeout",
    )
    assert timed_out.status == "error"
    assert timed_out.results[0].status == "timed_out"
