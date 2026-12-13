"""Centralized Tracewise CLI color tokens and Rich theme."""

from __future__ import annotations

from typing import Final

from rich.theme import Theme

INK_HEX: Final[str] = "#11161B"
PAPER_HEX: Final[str] = "#F5F4EF"
SIGNAL_HEX: Final[str] = "#B7F36B"
SLATE_HEX: Final[str] = "#A7B0B8"
SECONDARY_LIGHT_HEX: Final[str] = "#59636D"
DARK_RAISED_HEX: Final[str] = "#20272D"


def build_rich_theme() -> Theme:
    """Return the centralized semantic Rich theme for Tracewise CLI output.

    Ordinary foreground text intentionally adapts to the user's terminal theme,
    while Signal Lime (#B7F36B) is paired strictly with Deep Ink (#11161B) so
    contrast stays high on both light and dark terminal backgrounds.
    """
    return Theme(
        {
            "primary": "",
            "secondary": "dim",
            "accent": f"bold {SIGNAL_HEX} on {INK_HEX}",
            "success": "bold green",
            "warning": "bold yellow",
            "error": "bold red",
            "info": "cyan",
            "muted": "dim",
            "border": "dim",
            "command": "bold cyan",
            "path": "cyan",
        }
    )


TRACEWISE_THEME: Final[Theme] = build_rich_theme()
