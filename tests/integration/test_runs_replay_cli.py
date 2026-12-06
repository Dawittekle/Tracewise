"""Integration tests for `tracewise runs` and `tracewise replay` CLI commands."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.errors import StorageError
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.core.scenario import NavigateStep, Scenario
from tracewise.storage.repository import RunRepository

runner = CliRunner()


@pytest.mark.integration
def test_runs_cli_list_show_latest_and_prune(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    repo = RunRepository(ws)
    now = datetime.now(UTC)

    for idx in range(2):
        run_id = f"run-cli-{idx}"
        art_dir = ws / "runs" / run_id
        art_dir.mkdir(parents=True, exist_ok=True)
        summary = RunSummary(
            run_id=run_id,
            base_url="http://127.0.0.1:8000",
            base_origin="http://127.0.0.1:8000",
            started_at=now,
            ended_at=now,
            duration_ms=15,
            status="passed",
            workers_used=1,
            artifact_dir=str(art_dir),
            results=[
                WorkerResult(
                    scenario_id="SC-001",
                    scenario_name="Smoke",
                    status="passed",
                    started_at=now,
                    ended_at=now,
                    duration_ms=15,
                )
            ],
        )
        repo.save_run(
            summary,
            scenarios=[
                Scenario(
                    id="SC-001",
                    name="Smoke",
                    steps=[NavigateStep(action="navigate", target="/")],
                )
            ],
        )

    res_list = runner.invoke(app, ["runs", "list", "--workspace", str(ws), "--json"])
    assert res_list.exit_code == 0
    assert len(json.loads(res_list.stdout)) == 2

    res_show = runner.invoke(app, ["runs", "show", "run-cli-0", "--workspace", str(ws), "--json"])
    assert res_show.exit_code == 0
    assert json.loads(res_show.stdout)["run_id"] == "run-cli-0"

    res_latest = runner.invoke(app, ["runs", "latest", "--workspace", str(ws), "--json"])
    assert res_latest.exit_code == 0

    res_prune_refused = runner.invoke(app, ["runs", "prune", "--workspace", str(ws), "--keep", "1"])
    assert res_prune_refused.exit_code != 0
    assert isinstance(res_prune_refused.exception, StorageError)

    res_prune_ok = runner.invoke(
        app, ["runs", "prune", "--workspace", str(ws), "--keep", "1", "--yes"]
    )
    assert res_prune_ok.exit_code == 0
    assert len(repo.list_runs()) == 1


@pytest.mark.integration
def test_replay_cli_invokes_orchestrator(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws = tmp_path / ".tracewise"
    repo = RunRepository(ws)
    now = datetime.now(UTC)

    summary = RunSummary(
        run_id="run-orig",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=10,
        status="passed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-R",
                scenario_name="Replayable",
                status="passed",
                started_at=now,
                ended_at=now,
                duration_ms=10,
            )
        ],
    )
    repo.save_run(
        summary,
        scenarios=[
            Scenario(
                id="SC-R",
                name="Replayable",
                steps=[NavigateStep(action="navigate", target="/")],
            )
        ],
    )

    async def _fake_execute(scenarios: list[Scenario], **kwargs: object) -> RunSummary:
        return RunSummary(
            run_id=str(kwargs["run_id"]),
            base_url=str(kwargs["base_url"]),
            base_origin="http://127.0.0.1:8000",
            started_at=now,
            ended_at=now,
            duration_ms=8,
            status="passed",
            workers_used=1,
            results=[
                WorkerResult(
                    scenario_id=scenarios[0].id,
                    scenario_name=scenarios[0].name,
                    status="passed",
                    started_at=now,
                    ended_at=now,
                    duration_ms=8,
                )
            ],
        )

    monkeypatch.setattr("tracewise.cli.replay_cmd.execute_scenarios", _fake_execute)

    res = runner.invoke(app, ["replay", "SC-R", "--workspace", str(ws), "--json"])
    assert res.exit_code == 0, res.stdout + res.stderr
    replayed = json.loads(res.stdout)
    assert replayed["status"] == "passed"
    assert len(repo.list_runs()) == 2
