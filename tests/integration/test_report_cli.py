"""Integration tests for offline `tracewise report` CLI command."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.execution import RunSummary, WorkerResult
from tracewise.storage.repository import RunRepository

runner = CliRunner()


@pytest.mark.integration
def test_report_cli_generates_offline_outputs(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    run_dir = ws / "runs" / "run-rep-cli"
    run_dir.mkdir(parents=True)

    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-rep-cli",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=12,
        status="passed",
        workers_used=1,
        artifact_dir=str(run_dir),
        results=[
            WorkerResult(
                scenario_id="SC-001",
                scenario_name="Browse",
                status="passed",
                started_at=now,
                ended_at=now,
                duration_ms=12,
            )
        ],
    )
    RunRepository(ws).save_run(summary)

    res = runner.invoke(
        app,
        ["report", "--latest", "--workspace", str(ws), "--format", "all"],
    )
    assert res.exit_code == 0, res.stdout + res.stderr
    assert (run_dir / "report.html").exists()
    assert (run_dir / "report.json").exists()
    assert (run_dir / "findings.json").exists()
    assert (run_dir / "report.md").exists()

    parsed = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    assert parsed["run"]["run_id"] == "run-rep-cli"
