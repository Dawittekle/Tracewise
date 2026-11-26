"""Explicit developer approval gate for medium/high-risk scenarios."""

from __future__ import annotations

import sys
from collections.abc import Callable

import typer

from tracewise.core.errors import EXIT_USAGE_OR_VALIDATION, ExecutionError
from tracewise.core.scenario import Scenario
from tracewise.core.target_policy import TargetScope


def requires_run_approval(scenarios: list[Scenario]) -> list[Scenario]:
    """Return all scenarios that require explicit developer approval."""
    return [sc for sc in scenarios if sc.requires_approval or sc.risk in {"medium", "high"}]


def _default_interactive_confirm(prompt_text: str) -> bool:
    if not sys.stdin.isatty():
        return False
    return typer.confirm(prompt_text, default=False)


def enforce_approval(
    scenarios: list[Scenario],
    *,
    approve_risky: bool,
    scope: TargetScope,
    interactive_confirm: Callable[[str], bool] | None = None,
) -> None:
    """Require explicit approval before executing medium/high-risk scenarios."""
    risky = requires_run_approval(scenarios)
    if not risky or approve_risky:
        return

    ids = ", ".join(f"{sc.id} ({sc.risk})" for sc in risky)
    confirm_fn = interactive_confirm or _default_interactive_confirm
    prompt = f"Approve running risky scenario(s) [{ids}] against {scope.base_origin}?"

    if confirm_fn(prompt):
        return

    raise ExecutionError(
        f"Approval required before executing risky scenario(s): {ids} against {scope.base_origin}.",
        code="approval_required",
        hint="Re-run with --approve-risky (or confirm interactively in a TTY).",
        exit_code=EXIT_USAGE_OR_VALIDATION,
    )
