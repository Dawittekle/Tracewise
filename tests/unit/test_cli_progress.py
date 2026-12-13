"""Unit tests for the Tracewise trace-inspired CLI progress indicator."""

from __future__ import annotations

import io

import pytest

from tracewise.cli.console import create_console_context
from tracewise.cli.progress import ASCII_TRACE_FRAMES, UNICODE_TRACE_FRAMES, trace_status


class _FakeTTY(io.TextIOWrapper):
    def __init__(self, *, encoding: str = "utf-8") -> None:
        super().__init__(io.BytesIO(), encoding=encoding, write_through=True)

    def isatty(self) -> bool:
        return True

    def captured(self) -> str:
        self.flush()
        raw = self.buffer
        assert isinstance(raw, io.BytesIO)
        return raw.getvalue().decode(self.encoding or "utf-8", errors="replace")


class _FakePipe(io.StringIO):
    def isatty(self) -> bool:
        return False


@pytest.mark.unit
def test_trace_status_animates_only_on_interactive_tty_and_cleans_up() -> None:
    err_tty = _FakeTTY(encoding="utf-8")
    ctx = create_console_context(
        stdout_stream=_FakeTTY(),
        stderr_stream=err_tty,
        env={"TERM": "xterm-256color"},
    )
    assert ctx.animations_enabled
    with trace_status("Discovering routes…", ctx=ctx) as status:
        assert status.is_active
        assert status._renderable.frames == UNICODE_TRACE_FRAMES
        status.update("Discovering routes (2/10)…")
    assert not status.is_active


@pytest.mark.unit
def test_trace_status_uses_ascii_fallback_when_not_utf8() -> None:
    err_tty = _FakeTTY(encoding="ascii")
    ctx = create_console_context(
        stdout_stream=_FakeTTY(),
        stderr_stream=err_tty,
        env={"TERM": "xterm-256color"},
    )
    assert not ctx.unicode_enabled
    with trace_status("Running load profile…", ctx=ctx) as status:
        assert status._renderable.frames == ASCII_TRACE_FRAMES


@pytest.mark.unit
@pytest.mark.parametrize("exc_cls", [RuntimeError, KeyboardInterrupt])
def test_trace_status_stops_cleanly_on_exception_or_interrupt(
    exc_cls: type[BaseException],
) -> None:
    err_tty = _FakeTTY()
    ctx = create_console_context(
        stdout_stream=_FakeTTY(),
        stderr_stream=err_tty,
        env={"TERM": "xterm-256color"},
    )
    status_ref = None
    with pytest.raises(exc_cls), trace_status("Executing scenarios…", ctx=ctx) as status:
        status_ref = status
        assert status.is_active
        raise exc_cls("stopped")
    assert status_ref is not None
    assert not status_ref.is_active


@pytest.mark.unit
def test_trace_status_silent_in_non_tty_ci_quiet_no_color_and_json() -> None:
    scenarios = [
        create_console_context(
            stdout_stream=_FakePipe(),
            stderr_stream=_FakePipe(),
            env={"TERM": "xterm-256color"},
        ),
        create_console_context(
            stdout_stream=_FakeTTY(),
            stderr_stream=_FakeTTY(),
            env={"TERM": "xterm-256color", "CI": "true"},
        ),
        create_console_context(
            quiet=True,
            stdout_stream=_FakeTTY(),
            stderr_stream=_FakeTTY(),
            env={"TERM": "xterm-256color"},
        ),
        create_console_context(
            no_color=True,
            stdout_stream=_FakeTTY(),
            stderr_stream=_FakeTTY(),
            env={"TERM": "xterm-256color"},
        ),
        create_console_context(
            json_output=True,
            stdout_stream=_FakeTTY(),
            stderr_stream=_FakeTTY(),
            env={"TERM": "xterm-256color"},
        ),
    ]
    for ctx in scenarios:
        with trace_status("Discovering routes…", ctx=ctx, json_output=ctx.json_output) as status:
            assert not status.is_active
            status.update("Should stay silent")
        stream = ctx.err.file
        text = stream.captured() if isinstance(stream, _FakeTTY) else stream.getvalue()  # type: ignore[attr-defined]
        assert "\x1b[" not in text
