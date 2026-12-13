"""Integration tests verifying byte-for-byte JSON stdout purity across CLI commands."""

from __future__ import annotations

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
def test_json_commands_emit_pure_json_without_ansi_or_decorations(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    ws.mkdir(parents=True)

    now = datetime.now(UTC)
    summary = RunSummary(
        run_id="run-json-purity",
        base_url="http://127.0.0.1:8000",
        base_origin="http://127.0.0.1:8000",
        started_at=now,
        ended_at=now,
        duration_ms=10,
        status="passed",
        workers_used=1,
        results=[
            WorkerResult(
                scenario_id="SC-001",
                scenario_name="Smoke",
                status="passed",
                started_at=now,
                ended_at=now,
                duration_ms=10,
            )
        ],
    )
    RunRepository(ws).save_run(summary)

    commands = [
        ["doctor", "--workspace", str(ws), "--json"],
        ["scenario", "list", "--dir", "examples/scenarios", "--workspace", str(ws), "--json"],
        [
            "scenario",
            "show",
            "SC-001",
            "--dir",
            "examples/scenarios",
            "--workspace",
            str(ws),
            "--json",
        ],
        ["runs", "list", "--workspace", str(ws), "--json"],
        ["runs", "show", "run-json-purity", "--workspace", str(ws), "--json"],
        ["runs", "latest", "--workspace", str(ws), "--json"],
        [
            "load",
            "--profile",
            "examples/perf-profiles/demo-smoke.yaml",
            "--import-summary",
            "tests/fixtures/k6_summary_sample.json",
            "--workspace",
            str(ws),
            "--json",
        ],
    ]

    for args in commands:
        res = runner.invoke(app, args)
        assert res.exit_code == 0, f"{args} failed: {res.stdout}\n{res.stderr}"
        assert "\x1b[" not in res.stdout
        assert "\x1b[" not in res.stderr
        parsed = json.loads(res.stdout)
        assert isinstance(parsed, (dict, list))
