"""Integration tests for `tracewise init` and `tracewise doctor` CLI commands."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import main
from tracewise.config.loader import load_config

runner = CliRunner()


@pytest.mark.integration
def test_init_and_doctor_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tracewise.cli.app import app

    ws = tmp_path / ".tracewise"
    monkeypatch.chdir(tmp_path)

    res_init = runner.invoke(
        app,
        ["init", "--workspace", str(ws), "--url", "http://localhost:3000", "--name", "demo"],
    )
    assert res_init.exit_code == 0
    assert (ws / "config.yaml").exists()

    cfg = load_config(workspace=ws)
    assert cfg.project.name == "demo"
    assert cfg.target.base_url == "http://localhost:3000"
    assert cfg.target.allowed_origins == ["http://localhost:3000"]

    res_doctor = runner.invoke(app, ["doctor", "--workspace", str(ws), "--json"])
    assert res_doctor.exit_code == 0
    payload = json.loads(res_doctor.stdout)
    assert payload["overall_status"] in {"ok", "warn"}
    assert len(payload["checks"]) == 5


@pytest.mark.integration
def test_init_refuses_overwrite_without_force(tmp_path: Path) -> None:
    from tracewise.cli.app import app
    from tracewise.core.errors import ConfigError

    ws = tmp_path / ".tracewise"
    first = runner.invoke(app, ["init", "--workspace", str(ws)])
    assert first.exit_code == 0

    second = runner.invoke(app, ["init", "--workspace", str(ws)])
    assert second.exit_code != 0
    assert isinstance(second.exception, ConfigError)
    assert callable(main)
