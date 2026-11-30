"""End-to-end CLI tests for `tracewise test`."""

import json
from pathlib import Path

import pytest
from tests.fixtures.demo_server import DemoServerHandle
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.errors import ExecutionError

runner = CliRunner()


@pytest.mark.browser
@pytest.mark.integration
def test_cli_test_requires_approval_for_risky_and_succeeds_with_flag(
    demo_server: DemoServerHandle,
    tmp_path: Path,
) -> None:
    ws = tmp_path / ".tracewise"

    blocked = runner.invoke(
        app,
        [
            "test",
            "--url",
            demo_server.base_url,
            "--scenarios",
            "examples/scenarios",
            "--workspace",
            str(ws),
        ],
    )
    assert blocked.exit_code != 0
    assert isinstance(blocked.exception, ExecutionError)
    assert blocked.exception.code == "approval_required"

    ok = runner.invoke(
        app,
        [
            "test",
            "--url",
            demo_server.base_url,
            "--scenarios",
            "examples/scenarios",
            "--workspace",
            str(ws),
            "--workers",
            "2",
            "--approve-risky",
            "--json",
        ],
    )
    assert ok.exit_code == 0, ok.stdout + ok.stderr
    summary = json.loads(ok.stdout)
    assert summary["status"] == "passed"
    assert len(summary["results"]) == 4
