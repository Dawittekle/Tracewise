"""`tracewise doctor` CLI command."""

from pathlib import Path
from typing import Annotated

import typer
from rich import box
from rich.table import Table

from tracewise.cli.console import emit_json, get_console_context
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
        emit_json(report.model_dump_json(indent=2))
    else:
        ctx = get_console_context()
        if not ctx.quiet:
            table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
            table.add_column("Status", no_wrap=True)
            table.add_column("Check", style="command", no_wrap=True)
            table.add_column("Detail")
            style_map = {"ok": "success", "warn": "warning", "fail": "error"}
            for check in report.checks:
                badge = f"[{check.status.upper()}]"
                style = style_map.get(check.status, "primary")
                detail = check.detail
                if check.remediation:
                    detail = f"{detail}\n-> {check.remediation}"
                table.add_row(f"[{style}]{badge}[/{style}]", check.name, detail)
            ctx.out.print(table)

    if report.has_failures:
        raise typer.Exit(code=EXIT_FAILURE)
