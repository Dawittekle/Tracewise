"""Centralized CLI console creation, TTY/color detection, and stream separation."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from typing import IO, Final

import typer
from rich.console import Console

from tracewise.cli.theme import TRACEWISE_THEME
from tracewise.core.errors import TracewiseError

PLAIN_TERMS: Final[frozenset[str]] = frozenset({"dumb", "unknown"})


def _is_tty(stream: IO[str] | None) -> bool:
    if stream is None:
        return False
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty())


def _supports_unicode(stream: IO[str] | None) -> bool:
    encoding = (getattr(stream, "encoding", None) or "").lower()
    return "utf" in encoding


def is_color_disabled_by_env(env: Mapping[str, str] | None = None) -> bool:
    """Return True when environment variables disable terminal color."""
    source = os.environ if env is None else env
    if source.get("NO_COLOR", "") != "":
        return True
    term = source.get("TERM", "").strip().lower()
    return term in PLAIN_TERMS


def should_enable_color(
    *,
    stream: IO[str] | None = None,
    no_color: bool = False,
    json_output: bool = False,
    env: Mapping[str, str] | None = None,
) -> bool:
    """Determine whether ANSI color is permitted for the given stream."""
    if no_color or json_output or is_color_disabled_by_env(env):
        return False
    return _is_tty(stream)


def should_enable_animations(
    *,
    stream: IO[str] | None = None,
    quiet: bool = False,
    no_color: bool = False,
    json_output: bool = False,
    env: Mapping[str, str] | None = None,
) -> bool:
    """Determine whether live terminal spinners/animations are permitted."""
    source = os.environ if env is None else env
    if quiet or json_output or no_color or is_color_disabled_by_env(source):
        return False
    if source.get("CI", "").strip() != "":
        return False
    return _is_tty(stream)


@dataclass(frozen=True)
class ConsoleContext:
    """Presentation configuration and separated stdout/stderr Rich consoles."""

    out: Console
    err: Console
    color_enabled: bool
    animations_enabled: bool
    unicode_enabled: bool
    quiet: bool = False
    verbose: bool = False
    no_color: bool = False
    json_output: bool = False


def create_console_context(
    *,
    quiet: bool = False,
    verbose: bool = False,
    no_color: bool = False,
    json_output: bool = False,
    stdout_stream: IO[str] | None = None,
    stderr_stream: IO[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> ConsoleContext:
    """Build a ConsoleContext respecting TTY, NO_COLOR, TERM, --no-color, and --quiet."""
    out_stream = sys.stdout if stdout_stream is None else stdout_stream
    err_stream = sys.stderr if stderr_stream is None else stderr_stream

    out_color = should_enable_color(
        stream=out_stream,
        no_color=no_color,
        json_output=json_output,
        env=env,
    )
    err_color = should_enable_color(
        stream=err_stream,
        no_color=no_color,
        json_output=json_output,
        env=env,
    )
    animations = should_enable_animations(
        stream=err_stream,
        quiet=quiet,
        no_color=no_color,
        json_output=json_output,
        env=env,
    )

    out_console = Console(
        file=out_stream,
        theme=TRACEWISE_THEME,
        no_color=not out_color,
        color_system="auto" if out_color else None,
        highlight=False,
        soft_wrap=True,
    )
    err_console = Console(
        file=err_stream,
        theme=TRACEWISE_THEME,
        no_color=not err_color,
        color_system="auto" if err_color else None,
        highlight=False,
        soft_wrap=True,
    )
    return ConsoleContext(
        out=out_console,
        err=err_console,
        color_enabled=out_color or err_color,
        animations_enabled=animations,
        unicode_enabled=_supports_unicode(err_stream),
        quiet=quiet,
        verbose=verbose,
        no_color=no_color,
        json_output=json_output,
    )


_ACTIVE_CONTEXT: ConsoleContext | None = None


def set_console_context(ctx: ConsoleContext | None) -> None:
    """Set or clear the active CLI ConsoleContext."""
    global _ACTIVE_CONTEXT
    _ACTIVE_CONTEXT = ctx


def get_console_context(*, json_output: bool = False) -> ConsoleContext:
    """Return the active ConsoleContext or create one from current process defaults."""
    if _ACTIVE_CONTEXT is None:
        return create_console_context(json_output=json_output)
    if json_output and not _ACTIVE_CONTEXT.json_output:
        return create_console_context(
            quiet=_ACTIVE_CONTEXT.quiet,
            verbose=_ACTIVE_CONTEXT.verbose,
            no_color=_ACTIVE_CONTEXT.no_color,
            json_output=True,
            stdout_stream=_ACTIVE_CONTEXT.out.file,
            stderr_stream=_ACTIVE_CONTEXT.err.file,
        )
    return _ACTIVE_CONTEXT


def emit_json(payload: str) -> None:
    """Emit raw machine-readable JSON directly to stdout without Rich formatting."""
    typer.echo(payload)


def print_error(exc: TracewiseError, ctx: ConsoleContext | None = None) -> None:
    """Render a structured TracewiseError cleanly to stderr."""
    active = ctx or get_console_context()
    if not active.color_enabled:
        typer.echo(exc.format_for_cli(), err=True)
        return
    active.err.print(f"[error]Error [{exc.code}]:[/error] {exc.message}", markup=True)
    if exc.hint:
        active.err.print(f"[muted]Hint:[/muted] {exc.hint}", markup=True)
