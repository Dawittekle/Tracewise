"""End-to-end clean-workspace workflow tests (with and without browser)."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from tests.fixtures.demo_server import DemoServerHandle
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.scenario import Scenario

runner = CliRunner()


@pytest.mark.integration
def test_e2e_deterministic_cli_pipeline_without_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws = tmp_path / ".tracewise"

    assert (
        runner.invoke(
            app,
            ["init", "--workspace", str(ws), "--url", "http://127.0.0.1:8000", "--name", "e2e"],
        ).exit_code
        == 0
    )
    assert runner.invoke(app, ["doctor", "--workspace", str(ws), "--json"]).exit_code == 0
    assert runner.invoke(app, ["scenario", "validate", "examples/scenarios"]).exit_code == 0

    async def _fake_exec(scenarios: list[Scenario], **kwargs: object) -> RunSummary:
        now = datetime.now(UTC)
        return RunSummary(
            run_id=str(kwargs["run_id"]),
            base_url=str(kwargs["base_url"]),
            base_origin="http://127.0.0.1:8000",
            started_at=now,
            ended_at=now,
            duration_ms=10,
            status="passed",
            workers_used=1,
            artifact_dir=str(kwargs["artifact_dir"]),
            results=[
                WorkerResult(
                    scenario_id=sc.id,
                    scenario_name=sc.name,
                    status="passed",
                    started_at=now,
                    ended_at=now,
                    duration_ms=5,
                )
                for sc in scenarios
            ],
        )

    monkeypatch.setattr("tracewise.cli.test_cmd.execute_scenarios", _fake_exec)
    test_res = runner.invoke(
        app,
        [
            "test",
            "--workspace",
            str(ws),
            "--scenarios",
            "examples/scenarios",
            "--approve-risky",
            "--json",
        ],
    )
    assert test_res.exit_code == 0, test_res.stdout + test_res.stderr
    run_id = json.loads(test_res.stdout)["run_id"]

    assert runner.invoke(app, ["runs", "latest", "--workspace", str(ws)]).exit_code == 0
    assert (
        runner.invoke(
            app,
            ["report", "--run", run_id, "--workspace", str(ws), "--format", "all"],
        ).exit_code
        == 0
    )
    assert (ws / "runs" / run_id / "report.html").exists()
    assert (
        runner.invoke(
            app,
            [
                "load",
                "--profile",
                "examples/perf-profiles/demo-smoke.yaml",
                "--workspace",
                str(ws),
                "--dry-run",
            ],
        ).exit_code
        == 0
    )


@pytest.mark.browser
@pytest.mark.integration
def test_e2e_browser_scan_test_and_report(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    ws = tmp_path / ".tracewise"
    assert (
        runner.invoke(
            app,
            ["init", "--workspace", str(ws), "--url", demo_server.base_url],
        ).exit_code
        == 0
    )
    assert runner.invoke(app, ["scan", "--workspace", str(ws)]).exit_code == 0
    assert (ws / "app_model.json").exists()

    test_res = runner.invoke(
        app,
        [
            "test",
            "--workspace",
            str(ws),
            "--scenarios",
            "examples/scenarios/SC-001-browse-product.json",
            "--json",
        ],
    )
    assert test_res.exit_code == 0, test_res.stdout + test_res.stderr
    run_id = json.loads(test_res.stdout)["run_id"]
    assert (ws / "runs" / run_id / "report.html").exists()
