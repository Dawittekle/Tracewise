"""Unit tests for centralized CLI theme, console detection, and --no-color rules."""

from __future__ import annotations

import io
import json
import sys

import pytest
import typer.rich_utils
from typer.testing import CliRunner

from tracewise.cli.app import app, main
from tracewise.cli.console import (
    create_console_context,
    emit_json,
    print_error,
    should_enable_animations,
    should_enable_color,
)
from tracewise.cli.theme import INK_HEX, PAPER_HEX, SIGNAL_HEX, build_rich_theme
from tracewise.core.errors import ConfigError

runner = CliRunner()


class _FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True


class _FakePipe(io.StringIO):
    def isatty(self) -> bool:
        return False


@pytest.mark.unit
def test_theme_tokens_and_semantic_keys() -> None:
    theme = build_rich_theme()
    assert INK_HEX == "#11161B"
    assert PAPER_HEX == "#F5F4EF"
    assert SIGNAL_HEX == "#B7F36B"
    for key in (
        "primary",
        "secondary",
        "accent",
        "success",
        "warning",
        "error",
        "info",
        "muted",
        "border",
        "command",
        "path",
    ):
        assert key in theme.styles


@pytest.mark.unit
@pytest.mark.parametrize("term", ["dumb", "unknown", "DUMB"])
def test_color_and_animation_disabled_for_plain_terms_and_env(term: str) -> None:
    tty = _FakeTTY()
    assert not should_enable_color(stream=tty, env={"TERM": term})
    assert not should_enable_animations(stream=tty, env={"TERM": term})

    assert not should_enable_color(stream=tty, env={"NO_COLOR": "1"})
    assert not should_enable_animations(stream=tty, env={"NO_COLOR": "1"})

    assert not should_enable_color(stream=tty, no_color=True, env={"TERM": "xterm-256color"})
    assert not should_enable_animations(stream=tty, no_color=True, env={"TERM": "xterm-256color"})

    assert not should_enable_color(stream=_FakePipe(), env={"TERM": "xterm-256color"})
    assert not should_enable_animations(stream=tty, quiet=True, env={"TERM": "xterm-256color"})
    assert not should_enable_animations(stream=tty, env={"TERM": "xterm-256color", "CI": "true"})
    assert not should_enable_color(stream=tty, json_output=True, env={"TERM": "xterm-256color"})


@pytest.mark.unit
def test_color_and_animation_enabled_only_for_interactive_tty() -> None:
    tty = _FakeTTY()
    env = {"TERM": "xterm-256color"}
    assert should_enable_color(stream=tty, env=env)
    assert should_enable_animations(stream=tty, env=env)


@pytest.mark.unit
def test_console_error_output_respects_no_color_and_tty() -> None:
    err_plain = _FakeTTY()
    ctx_plain = create_console_context(
        no_color=True,
        stdout_stream=_FakeTTY(),
        stderr_stream=err_plain,
        env={"TERM": "xterm-256color"},
    )
    assert not ctx_plain.color_enabled
    assert not ctx_plain.animations_enabled
    err_plain.truncate(0)
    err_plain.seek(0)
    print_error(ConfigError("Bad config", hint="Fix config.yaml"), ctx_plain)
    # In --no-color mode, print_error delegates cleanly without Rich ANSI sequences.
    assert "\x1b[" not in err_plain.getvalue()

    err_tty = _FakeTTY()
    ctx_tty = create_console_context(
        stdout_stream=_FakeTTY(),
        stderr_stream=err_tty,
        env={"TERM": "xterm-256color"},
    )
    assert ctx_tty.color_enabled
    print_error(ConfigError("Bad config", hint="Fix config.yaml"), ctx_tty)
    rendered = err_tty.getvalue()
    assert "Bad config" in rendered
    assert "Fix config.yaml" in rendered


@pytest.mark.unit
def test_cli_no_color_help_and_env_produce_zero_ansi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(typer.rich_utils, "COLOR_SYSTEM", "auto")
    monkeypatch.setattr(typer.rich_utils, "FORCE_TERMINAL", None)

    res = runner.invoke(app, ["--no-color", "--help"])
    assert res.exit_code == 0
    assert "Local-first web application testing CLI." in res.stdout
    assert "\x1b[" not in res.stdout

    res_term = runner.invoke(app, ["--help"], env={"TERM": "unknown"})
    assert res_term.exit_code == 0
    assert "\x1b[" not in res_term.stdout

    # Verify main() handles --no-color and restores rich_utils state cleanly.
    monkeypatch.setattr(sys, "argv", ["tracewise", "--no-color", "--version"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 0


@pytest.mark.unit
def test_emit_json_outputs_pure_json(capsys: pytest.CaptureFixture[str]) -> None:
    payload = json.dumps({"status": "ok", "count": 2}, indent=2)
    emit_json(payload)
    captured = capsys.readouterr()
    assert "\x1b[" not in captured.out
    assert json.loads(captured.out) == {"status": "ok", "count": 2}
