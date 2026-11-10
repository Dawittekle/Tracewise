"""`tracewise doctor` CLI command."""

from pathlib import Path
from typing import Annotated

import typer

from tracewise.config.doctor import run_doctor
from tracewise.core.errors import EXIT_FAILURE


def doctor_command(
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace",
            "-w",
            help="Workspace directory to inspect (defaults to .tracewise).",
        ),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            help="Explicit path to config.yaml.",
        ),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option(
            "--json",
            help="Emit diagnostic results as JSON.",
        ),
    ] = False,
) -> None:
    """Check Python, workspace, configuration, and optional tool availability."""
    report = run_doctor(workspace=workspace, config_path=config)

    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        for check in report.checks:
            badge = check.status.upper()
            typer.echo(f"[{badge}] {check.name}: {check.detail}")
            if check.remediation:
                typer.echo(f"       -> {check.remediation}")

    if report.has_failures:
        raise typer.Exit(code=EXIT_FAILURE)
