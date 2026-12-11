"""Unit tests for the root Tracewise CLI shell."""

import pytest
from typer.testing import CliRunner

from tracewise import __version__
from tracewise.cli.app import app

runner = CliRunner()


@pytest.mark.unit
def test_cli_help() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Local-first web application testing CLI." in result.stdout


@pytest.mark.unit
def test_cli_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"tracewise {__version__}" in result.stdout
