"""Integration tests for `tracewise scenario` CLI commands and repository safety."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.errors import ValidationError
from tracewise.scenarios.repository import discover_scenario_files

runner = CliRunner()


@pytest.mark.integration
def test_scenario_validate_list_and_show_examples() -> None:
    res_val = runner.invoke(app, ["scenario", "validate", "examples/scenarios"])
    assert res_val.exit_code == 0, res_val.stdout + res_val.stderr
    assert "SC-001" in res_val.stdout
    assert "SC-004" in res_val.stdout

    res_list = runner.invoke(
        app,
        ["scenario", "list", "--dir", "examples/scenarios", "--json"],
    )
    assert res_list.exit_code == 0, res_list.stdout + res_list.stderr
    listed = json.loads(res_list.stdout)
    assert [item["id"] for item in listed] == ["SC-001", "SC-002", "SC-003", "SC-004"]

    res_show = runner.invoke(
        app,
        ["scenario", "show", "SC-001", "--dir", "examples/scenarios", "--json"],
    )
    assert res_show.exit_code == 0, res_show.stdout + res_show.stderr
    shown = json.loads(res_show.stdout)
    assert shown["id"] == "SC-001"
    assert shown["schema_version"] == 1


@pytest.mark.integration
def test_scenario_validate_rejects_invalid_file(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.json"
    bad_file.write_text('{"schema_version": 1, "id": "BAD", "name": "bad", "steps": []}')

    res = runner.invoke(app, ["scenario", "validate", str(bad_file)])
    assert res.exit_code != 0
    assert isinstance(res.exception, ValidationError)


@pytest.mark.security
@pytest.mark.integration
def test_scenario_repository_blocks_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text('{"schema_version": 1, "id": "OUT", "name": "out", "steps": []}')

    sc_dir = tmp_path / "scenarios"
    sc_dir.mkdir()
    escape = sc_dir / "escape.json"
    escape.symlink_to(outside)

    with pytest.raises(ValidationError, match="outside"):
        discover_scenario_files(sc_dir)
