"""Environment and dependency diagnostics for `tracewise doctor`."""

import importlib.util
import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_config_path, resolve_workspace_dir
from tracewise.core.errors import ConfigError

CheckStatus = Literal["ok", "warn", "fail"]


class CheckResult(BaseModel):
    """Single diagnostic check result."""

    name: str
    status: CheckStatus
    detail: str
    remediation: str | None = None


class DoctorReport(BaseModel):
    """Aggregated environment diagnostic report."""

    checks: list[CheckResult]
    overall_status: CheckStatus

    @property
    def has_failures(self) -> bool:
        return any(check.status == "fail" for check in self.checks)


def _check_python_version(version_info: tuple[int, int, int]) -> CheckResult:
    major, minor, micro = version_info
    ver_str = f"{major}.{minor}.{micro}"
    if (major, minor) >= (3, 12) and (major, minor) < (3, 14):
        return CheckResult(name="python", status="ok", detail=f"Python {ver_str}")
    return CheckResult(
        name="python",
        status="fail",
        detail=f"Unsupported Python {ver_str} (expected >=3.12,<3.14).",
        remediation="Use Python 3.12 or 3.13 (e.g., via `uv python install 3.13`).",
    )


def _check_workspace(workspace_dir: Path, config_path: Path) -> CheckResult:
    if workspace_dir.exists():
        if not workspace_dir.is_dir():
            return CheckResult(
                name="workspace",
                status="fail",
                detail=f"Workspace path '{workspace_dir}' exists and is not a directory.",
                remediation=(
                    "Remove the conflicting file or pass --workspace with a directory path."
                ),
            )
        if not os.access(workspace_dir, os.W_OK | os.X_OK):
            return CheckResult(
                name="workspace",
                status="fail",
                detail=f"Workspace directory '{workspace_dir}' is not writable.",
                remediation="Check directory permissions or volume mount ownership.",
            )
    else:
        parent = workspace_dir.parent
        if not parent.exists() or not os.access(parent, os.W_OK | os.X_OK):
            return CheckResult(
                name="workspace",
                status="fail",
                detail=f"Cannot create workspace '{workspace_dir}' (parent not writable).",
                remediation="Run inside a writable project directory or pass --workspace.",
            )

    if config_path.exists():
        try:
            load_config(config_path=config_path, workspace=workspace_dir)
        except ConfigError as exc:
            return CheckResult(
                name="workspace",
                status="fail",
                detail=f"Invalid config at '{config_path}': {exc.message}",
                remediation=exc.hint,
            )
        return CheckResult(
            name="workspace",
            status="ok",
            detail=f"Workspace '{workspace_dir}' writable; config '{config_path.name}' valid.",
        )

    return CheckResult(
        name="workspace",
        status="ok",
        detail=f"Workspace '{workspace_dir}' ready (no config.yaml yet; run `tracewise init`).",
    )


def _default_playwright_probe() -> tuple[bool, str]:
    spec = importlib.util.find_spec("playwright")
    if spec is None:
        return False, "Playwright Python package is not installed."
    return True, "Playwright Python package is installed."


def _check_playwright(probe: Callable[[], tuple[bool, str]]) -> CheckResult:
    available, detail = probe()
    if available:
        return CheckResult(name="playwright", status="ok", detail=detail)
    return CheckResult(
        name="playwright",
        status="warn",
        detail=detail,
        remediation=(
            "Browser automation requires Playwright + Chromium (added in later phases or Docker)."
        ),
    )


def _check_k6(which_fn: Callable[[str], str | None]) -> CheckResult:
    k6_path = which_fn("k6")
    if k6_path:
        return CheckResult(name="k6", status="ok", detail=f"k6 found at '{k6_path}'.")
    return CheckResult(
        name="k6",
        status="warn",
        detail="Grafana k6 executable not found on PATH (optional until performance testing).",
        remediation="Install k6 natively or use the optional Docker k6 workflow when needed.",
    )


def _check_container_shm(
    *,
    is_container: bool,
    shm_path: Path = Path("/dev/shm"),
) -> CheckResult:
    if not is_container:
        return CheckResult(
            name="container_shm",
            status="ok",
            detail="Native host environment detected.",
        )

    if not shm_path.exists():
        return CheckResult(
            name="container_shm",
            status="warn",
            detail="Container detected, but /dev/shm is unavailable.",
            remediation="Configure `shm_size: 2gb` (or `--ipc=host`) when running Chromium.",
        )

    usage = shutil.disk_usage(shm_path)
    total_mb = usage.total // (1024 * 1024)
    if total_mb < 256:
        return CheckResult(
            name="container_shm",
            status="warn",
            detail=(
                f"Container /dev/shm is {total_mb} MB (< 256 MB); Chromium may crash under load."
            ),
            remediation="Set `shm_size: 2gb` in compose.yaml or pass `--shm-size=2g`.",
        )
    return CheckResult(
        name="container_shm",
        status="ok",
        detail=f"Container /dev/shm is {total_mb} MB.",
    )


def run_doctor(
    *,
    workspace: Path | None = None,
    config_path: Path | None = None,
    cwd: Path | None = None,
    python_version: tuple[int, int, int] | None = None,
    playwright_probe: Callable[[], tuple[bool, str]] | None = None,
    which_fn: Callable[[str], str | None] | None = None,
    is_container: bool | None = None,
    shm_path: Path = Path("/dev/shm"),
) -> DoctorReport:
    """Run all non-destructive environment diagnostics."""
    resolved_ws = resolve_workspace_dir(workspace, cwd=cwd)
    resolved_cfg = resolve_config_path(config_path=config_path, workspace=resolved_ws, cwd=cwd)

    ver = python_version or (
        sys.version_info.major,
        sys.version_info.minor,
        sys.version_info.micro,
    )
    in_container = is_container if is_container is not None else Path("/.dockerenv").exists()

    checks = [
        _check_python_version(ver),
        _check_workspace(resolved_ws, resolved_cfg),
        _check_playwright(playwright_probe or _default_playwright_probe),
        _check_k6(which_fn or shutil.which),
        _check_container_shm(is_container=in_container, shm_path=shm_path),
    ]

    if any(c.status == "fail" for c in checks):
        overall: CheckStatus = "fail"
    elif any(c.status == "warn" for c in checks):
        overall = "warn"
    else:
        overall = "ok"

    return DoctorReport(checks=checks, overall_status=overall)
