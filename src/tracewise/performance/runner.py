"""Controlled Grafana k6 subprocess runner and explicit approval gate."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import typer

from tracewise.core.errors import EXIT_USAGE_OR_VALIDATION, PerformanceError
from tracewise.core.performance import LoadProfile, LoadRunMetrics
from tracewise.core.target_policy import TargetScope
from tracewise.credentials.subprocess_env import build_sanitized_subprocess_env
from tracewise.performance.parser import build_generator_environment, parse_k6_summary
from tracewise.performance.preview import format_dry_run_preview
from tracewise.performance.script_generator import generate_k6_script


def _default_confirm(prompt: str) -> bool:
    if not sys.stdin.isatty():
        return False
    return typer.confirm(prompt, default=False)


def enforce_load_approval(
    profile: LoadProfile,
    scope: TargetScope,
    *,
    approve_load: bool,
    confirm_target: str | None,
    interactive_confirm: Callable[[str], bool] | None = None,
) -> None:
    """Require explicit developer approval naming the target origin and workload."""
    if approve_load:
        if confirm_target != scope.base_origin:
            raise PerformanceError(
                f"--confirm-target '{confirm_target or '<missing>'}' does not match "
                f"target origin '{scope.base_origin}'.",
                code="load_approval_mismatch",
                hint=f"Pass --approve-load --confirm-target {scope.base_origin}",
                exit_code=EXIT_USAGE_OR_VALIDATION,
            )
        return

    preview = format_dry_run_preview(profile, scope)
    confirm_fn = interactive_confirm or _default_confirm
    prompt = (
        f"{preview}\n\n"
        f"Approve running k6 ({profile.vus} VUs for {profile.duration_seconds}s) "
        f"against {scope.base_origin}?"
    )
    if confirm_fn(prompt):
        return

    raise PerformanceError(
        f"Explicit approval required before running load test against {scope.base_origin}.",
        code="load_approval_required",
        hint=(
            f"Inspect with --dry-run, then re-run with "
            f"--approve-load --confirm-target {scope.base_origin}"
        ),
        exit_code=EXIT_USAGE_OR_VALIDATION,
    )


def _detect_k6_version(k6_exe: str) -> str | None:
    try:
        res = subprocess.run(
            [k6_exe, "version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
            env=build_sanitized_subprocess_env(),
        )
        if res.returncode == 0:
            return res.stdout.strip().splitlines()[0]
    except Exception:
        pass
    return None


def run_k6_profile(
    profile: LoadProfile,
    scope: TargetScope,
    *,
    output_dir: Path,
    k6_bin: str = "k6",
    timeout_grace_seconds: int = 30,
) -> LoadRunMetrics:
    """Execute a validated k6 script via subprocess (shell=False) and parse results."""
    resolved_k6 = shutil.which(k6_bin)
    if resolved_k6 is None:
        raise PerformanceError(
            f"Grafana k6 executable '{k6_bin}' was not found on PATH.",
            hint=(
                "Install k6 natively, or run `tracewise load --dry-run` and execute with "
                "`docker compose --profile perf run --rm k6`."
            ),
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    script_path = (output_dir / "script.js").resolve()
    summary_path = (output_dir / "summary.json").resolve()
    script_path.write_text(generate_k6_script(profile), encoding="utf-8")

    started_at = datetime.now(UTC)
    timeout_sec = profile.duration_seconds + timeout_grace_seconds
    cmd = [resolved_k6, "run", "--summary-export", str(summary_path), str(script_path)]

    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=build_sanitized_subprocess_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise PerformanceError(
            f"k6 execution exceeded {timeout_sec}s timeout and was terminated."
        ) from exc
    except OSError as exc:
        raise PerformanceError(f"Failed to launch k6 subprocess: {exc}") from exc

    ended_at = datetime.now(UTC)

    # k6 exits 99 when thresholds fail while still writing summary.json
    if proc.returncode not in {0, 99}:
        raise PerformanceError(
            f"k6 exited with code {proc.returncode}: {proc.stderr.strip() or proc.stdout.strip()}"
        )

    if not summary_path.is_file():
        raise PerformanceError("k6 completed without writing summary.json.")

    try:
        summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PerformanceError(f"Unable to parse k6 summary.json: {exc}") from exc

    k6_ver = _detect_k6_version(resolved_k6)
    generator = build_generator_environment(k6_version=k6_ver)
    return parse_k6_summary(
        summary_data,
        profile=profile,
        target_origin=scope.base_origin,
        generator=generator,
        started_at=started_at,
        ended_at=ended_at,
    )
