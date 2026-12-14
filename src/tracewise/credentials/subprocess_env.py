"""Environment scrubbing helper preventing secret leakage to child processes."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Final

PROVIDER_SECRET_ENV_VARS: Final[frozenset[str]] = frozenset(
    {
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "TRACEWISE_AI_API_KEY",
    }
)
_SECRET_SUFFIXES: Final[tuple[str, ...]] = ("_API_KEY", "_SECRET_KEY")


def build_sanitized_subprocess_env(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return an environment dictionary stripped of LLM provider API keys."""
    source = os.environ if environ is None else environ
    sanitized: dict[str, str] = {}
    for key, value in source.items():
        upper = key.upper()
        if upper in PROVIDER_SECRET_ENV_VARS:
            continue
        if upper.endswith(_SECRET_SUFFIXES):
            continue
        sanitized[key] = value
    return sanitized
