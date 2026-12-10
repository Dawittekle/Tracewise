"""Integration tests for `tracewise load` approval gate, dry-run, and import."""

import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.errors import PerformanceError
from tracewise.core.performance import LOCAL_GENERATOR_DISCLAIMER
from tracewise.performance.runner import enforce_load_approval, run_k6_profile
from tracewise.performance.validator import load_and_validate_profile
from tracewise.reporting.markdown_renderer import render_markdown_report
from tracewise.reporting.models import build_report_bundle
from tracewise.storage.repository import RunRepository

runner = CliRunner()


@pytest.mark.integration
def test_load_cli_dry_run_approval_and_import_summary(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"

    dry = runner.invoke(
        app,
        [
            "load",
            "--profile",
            "examples/perf-profiles/demo-smoke.yaml",
            "--workspace",
            str(ws),
            "--dry-run",
        ],
    )
    assert dry.exit_code == 0, dry.stdout + dry.stderr
    assert "PERF-DEMO-SMOKE" in dry.stdout
    assert LOCAL_GENERATOR_DISCLAIMER in dry.stdout

    # Without --approve-load / --confirm-target, execution is refused
    denied = runner.invoke(
        app,
        [
            "load",
            "--profile",
            "examples/perf-profiles/demo-smoke.yaml",
            "--workspace",
            str(ws),
        ],
    )
    assert denied.exit_code != 0
    assert isinstance(denied.exception, PerformanceError)
    assert denied.exception.code == "load_approval_required"

    # Importing a k6 summary persists to SQLite v2 load_runs table
    imported = runner.invoke(
        app,
        [
            "load",
            "--profile",
            "examples/perf-profiles/demo-smoke.yaml",
            "--workspace",
            str(ws),
            "--import-summary",
            "tests/fixtures/k6_summary_sample.json",
            "--json",
        ],
    )
    assert imported.exit_code == 0, imported.stdout + imported.stderr
    metrics = json.loads(imported.stdout)
    assert metrics["total_requests"] == 250

    stored = RunRepository(ws).list_load_runs()
    assert len(stored) == 1
    assert stored[0].profile_id == "PERF-DEMO-SMOKE"


@pytest.mark.integration
def test_run_k6_profile_with_mocked_subprocess(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile, scope = load_and_validate_profile(Path("examples/perf-profiles/demo-smoke.yaml"))
    enforce_load_approval(
        profile,
        scope,
        approve_load=True,
        confirm_target=scope.base_origin,
    )

    sample_json = Path("tests/fixtures/k6_summary_sample.json").read_text(encoding="utf-8")

    monkeypatch.setattr("tracewise.performance.runner.shutil.which", lambda _name: "/usr/bin/k6")

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "version":
            return subprocess.CompletedProcess(cmd, 0, stdout="k6 v0.55.0\n", stderr="")
        summary_idx = cmd.index("--summary-export") + 1
        Path(cmd[summary_idx]).write_text(sample_json, encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr("tracewise.performance.runner.subprocess.run", _fake_run)

    metrics = run_k6_profile(profile, scope, output_dir=tmp_path / "perf")
    assert metrics.total_requests == 250
    assert metrics.generator.k6_version == "k6 v0.55.0"

    # Verify separated Performance section renders in Markdown report
    from datetime import UTC, datetime

    from tracewise.core.execution import RunSummary

    now = datetime.now(UTC)
    dummy_run = RunSummary(
        run_id="run-perf-check",
        base_url=scope.base_origin,
        base_origin=scope.base_origin,
        started_at=now,
        ended_at=now,
        duration_ms=10,
        status="passed",
        workers_used=1,
    )
    md = render_markdown_report(build_report_bundle(dummy_run, performance_runs=[metrics]))
    assert "## API Performance Runs (Grafana k6)" in md
    assert "PERF-DEMO-SMOKE" in md
