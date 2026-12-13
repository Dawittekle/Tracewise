"""`tracewise runs` CLI subcommands (`list`, `show`, `latest`, `prune`)."""

import json
from pathlib import Path
from typing import Annotated

import typer
from rich import box
from rich.table import Table

from tracewise.cli.console import emit_json, get_console_context
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import EXIT_USAGE_OR_VALIDATION, StorageError
from tracewise.storage.repository import RunRepository

runs_app = typer.Typer(
    name="runs",
    help="Inspect and manage recorded Tracewise run history.",
    no_args_is_help=True,
)


@runs_app.command("list")
def list_runs_cmd(
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", min=1, max=200, help="Maximum runs to show."),
    ] = 20,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit run list as JSON."),
    ] = False,
) -> None:
    """List recorded runs ordered newest-first."""
    ws_dir = resolve_workspace_dir(workspace)
    rows = RunRepository(ws_dir).list_runs(limit=limit)

    if json_output:
        emit_json(json.dumps(rows, indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    if not rows:
        ctx.out.print("[muted]No recorded runs found.[/muted]")
        return

    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("Run ID", style="command", no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("Target", style="path")
    table.add_column("Duration", justify="right", no_wrap=True)
    table.add_column("Started", style="muted", no_wrap=True)
    for row in rows:
        st = str(row["status"])
        st_style = "success" if st == "passed" else "error"
        table.add_row(
            str(row["run_id"]),
            f"[{st_style}][{st.upper()}][/{st_style}]",
            str(row["base_url"]),
            f"{row['duration_ms']}ms",
            str(row["started_at"]),
        )
    ctx.out.print(table)


@runs_app.command("show")
def show_run_cmd(
    run_id: Annotated[str, typer.Argument(help="Run ID to inspect.")],
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit full RunSummary JSON."),
    ] = False,
) -> None:
    """Show details for a specific recorded run."""
    ws_dir = resolve_workspace_dir(workspace)
    summary = RunRepository(ws_dir).get_run(run_id)
    if json_output:
        emit_json(summary.model_dump_json(indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    st_style = "success" if summary.status == "passed" else "error"
    ctx.out.print(
        f"Run: [command]{summary.run_id}[/command] "
        f"([{st_style}]{summary.status.upper()}[/{st_style}])"
    )
    ctx.out.print(f"Target: [path]{summary.base_url}[/path] | Duration: {summary.duration_ms}ms")
    ctx.out.print(f"Scenarios: {len(summary.results)} | Findings: {len(summary.findings)}")
    for finding in summary.findings:
        ctx.out.print(
            f"  - [{finding.severity.upper()}/{finding.status}] {finding.id}: {finding.title}"
        )


@runs_app.command("latest")
def latest_run_cmd(
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit full RunSummary JSON."),
    ] = False,
) -> None:
    """Show the most recent recorded run."""
    ws_dir = resolve_workspace_dir(workspace)
    summary = RunRepository(ws_dir).get_latest_run()
    if json_output:
        emit_json(summary.model_dump_json(indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    st_style = "success" if summary.status == "passed" else "error"
    ctx.out.print(
        f"Run: [command]{summary.run_id}[/command] "
        f"([{st_style}]{summary.status.upper()}[/{st_style}])"
    )
    ctx.out.print(f"Target: [path]{summary.base_url}[/path] | Duration: {summary.duration_ms}ms")
    ctx.out.print(f"Scenarios: {len(summary.results)} | Findings: {len(summary.findings)}")


@runs_app.command("prune")
def prune_runs_cmd(
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    keep: Annotated[
        int | None,
        typer.Option("--keep", min=0, max=200, help="Number of recent runs to keep."),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Confirm deletion of old runs and artifact directories."),
    ] = False,
) -> None:
    """Delete old runs and their artifact directories beyond the retention limit."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(workspace=ws_dir)
    retention = keep if keep is not None else cfg.report.retention_runs

    if not yes:
        raise StorageError(
            f"Pruning will permanently delete runs older than the newest {retention} run(s).",
            hint="Re-run with --yes to confirm.",
            exit_code=EXIT_USAGE_OR_VALIDATION,
        )

    deleted = RunRepository(ws_dir).prune_runs(keep=retention)
    ctx = get_console_context()
    if not ctx.quiet:
        ctx.out.print(
            f"[success]Pruned {len(deleted)} old run(s)[/success] (kept newest {retention})."
        )
