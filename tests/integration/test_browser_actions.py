"""Browser integration tests for isolated context execution and all 11 actions."""

import json
from pathlib import Path

import pytest
from tests.fixtures.demo_server import DemoServerHandle

from tracewise.browser.manager import run_single_scenario
from tracewise.core.target_policy import TargetScope
from tracewise.scenarios.validator import load_scenario_file, parse_scenario_text


@pytest.mark.browser
@pytest.mark.integration
@pytest.mark.asyncio
async def test_execute_all_demo_scenarios_and_redaction(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    scope = TargetScope.from_base_url(demo_server.base_url)

    sc1 = load_scenario_file(Path("examples/scenarios/SC-001-browse-product.json"), scope=scope)
    res1 = await run_single_scenario(
        sc1,
        base_url=demo_server.base_url,
        scope=scope,
        artifact_dir=tmp_path / "run1",
    )
    assert res1.status == "passed"
    assert len(res1.action_results) == 8
    assert res1.action_results[-1].screenshot_path is not None
    assert Path(res1.action_results[-1].screenshot_path).exists()
    assert res1.trace_path is not None and Path(res1.trace_path).exists()

    sc2 = load_scenario_file(
        Path("examples/scenarios/SC-002-feedback-validation.json"), scope=scope
    )
    res2 = await run_single_scenario(
        sc2,
        base_url=demo_server.base_url,
        scope=scope,
        artifact_dir=tmp_path / "run2",
    )
    assert res2.status == "passed"

    sc3 = load_scenario_file(
        Path("examples/scenarios/SC-003-broken-page-detection.json"), scope=scope
    )
    res3 = await run_single_scenario(
        sc3,
        base_url=demo_server.base_url,
        scope=scope,
        artifact_dir=tmp_path / "run3",
    )
    assert res3.status == "passed"
    kinds = {obs.kind for obs in res3.observations}
    assert "pageerror" in kinds
    assert "http_error" in kinds

    sc4 = load_scenario_file(
        Path("examples/scenarios/SC-004-login-redaction-demo.json"), scope=scope
    )
    res4 = await run_single_scenario(
        sc4,
        base_url=demo_server.base_url,
        scope=scope,
        artifact_dir=tmp_path / "run4",
    )
    assert res4.status == "passed"
    password_action = res4.action_results[2]
    assert password_action.value_redacted is True
    assert "demo-secret-123" not in res4.model_dump_json()


@pytest.mark.browser
@pytest.mark.integration
@pytest.mark.asyncio
async def test_failed_assertion_and_redirect_blocking(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    scope = TargetScope.from_base_url(demo_server.base_url)

    failing = parse_scenario_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "SC-FAIL",
                "name": "Intentional assertion failure",
                "steps": [
                    {"action": "navigate", "target": "/"},
                    {
                        "action": "assert_text",
                        "target": {"role": "heading", "name": "Tracewise Demo Store"},
                        "expected": "NON_EXISTENT_TEXT",
                    },
                ],
            }
        )
    )
    res_fail = await run_single_scenario(
        failing,
        base_url=demo_server.base_url,
        scope=scope,
        action_timeout_ms=1_500,
        artifact_dir=tmp_path / "fail",
    )
    assert res_fail.status == "failed"
    assert res_fail.failure_screenshot_path is not None
    assert Path(res_fail.failure_screenshot_path).exists()

    redir = parse_scenario_text(
        json.dumps(
            {
                "schema_version": 1,
                "id": "SC-REDIR",
                "name": "External redirect blocked",
                "steps": [{"action": "navigate", "target": "/redirect-external"}],
            }
        )
    )
    res_redir = await run_single_scenario(
        redir,
        base_url=demo_server.base_url,
        scope=scope,
        action_timeout_ms=3_000,
    )
    assert res_redir.status == "error"
    assert any(obs.kind == "policy_blocked" for obs in res_redir.observations)
