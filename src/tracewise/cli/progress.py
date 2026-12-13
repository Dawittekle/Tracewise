"""Trace-inspired live terminal status indicator for long-running CLI operations."""

from __future__ import annotations

import time
from types import TracebackType
from typing import Final

from rich.live import Live
from rich.text import Text

from tracewise.cli.console import ConsoleContext, get_console_context

UNICODE_TRACE_FRAMES: Final[tuple[str, ...]] = (
    "╭─●  ",
    "──●─ ",
    "  ╰─●",
    " ──● ",
)
ASCII_TRACE_FRAMES: Final[tuple[str, ...]] = (
    "[o--]",
    "[-o-]",
    "[--o]",
    "[-o-]",
)


class _TraceRenderable:
    """Renderable pairing a compact moving trace-node motif with a status label."""

    def __init__(self, message: str, *, unicode_enabled: bool) -> None:
        self.unicode_enabled = unicode_enabled
        self.message = self._normalize_message(message)
        self.frames = UNICODE_TRACE_FRAMES if unicode_enabled else ASCII_TRACE_FRAMES
        self.started_at = time.monotonic()

    def _normalize_message(self, message: str) -> str:
        if self.unicode_enabled:
            return message
        return message.replace("…", "...").encode("ascii", errors="replace").decode("ascii")

    def __rich__(self) -> Text:
        idx = int((time.monotonic() - self.started_at) * 6) % len(self.frames)
        line = Text()
        line.append(self.frames[idx], style="accent")
        line.append(" ")
        line.append(self.message, style="primary")
        return line


class TraceStatus:
    """Context-managed trace progress status gated on interactive TTY stderr."""

    def __init__(
        self,
        message: str,
        *,
        ctx: ConsoleContext | None = None,
        json_output: bool = False,
    ) -> None:
        self._ctx = ctx or get_console_context(json_output=json_output)
        self._enabled = self._ctx.animations_enabled and not json_output and not self._ctx.quiet
        self._renderable = _TraceRenderable(
            message,
            unicode_enabled=self._ctx.unicode_enabled,
        )
        self._live: Live | None = None

    @property
    def is_active(self) -> bool:
        """Return True while the live terminal status is actively running."""
        return self._live is not None and self._live.is_started

    def update(self, message: str) -> None:
        """Update the displayed status label cleanly."""
        self._renderable.message = self._renderable._normalize_message(message)
        if self._live is not None and self._live.is_started:
            self._live.refresh()

    def __enter__(self) -> TraceStatus:
        if self._enabled:
            self._live = Live(
                self._renderable,
                console=self._ctx.err,
                transient=True,
                refresh_per_second=8,
            )
            self._live.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._live is not None:
            try:
                self._live.__exit__(exc_type, exc_val, exc_tb)
            finally:
                self._live = None


def trace_status(
    message: str,
    *,
    ctx: ConsoleContext | None = None,
    json_output: bool = False,
) -> TraceStatus:
    """Create a TraceStatus context manager for a genuinely long CLI operation."""
    return TraceStatus(message, ctx=ctx, json_output=json_output)
