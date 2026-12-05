"""`tracewise runs` CLI subcommands (`list`, `show`, `latest`, `prune`)."""

import json
from pathlib import Path
from typing import Annotated

import typer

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
        typer.echo(json.dumps(rows, indent=2))
        return

    if not rows:
        typer.echo("No recorded runs found.")
        return

    for row in rows:
        typer.echo(
            f"{row['run_id']}\t[{row['status']}]\t{row['base_url']}\t"
            f"({row['duration_ms']}ms, {row['started_at']})"
        )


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
        typer.echo(summary.model_dump_json(indent=2))
        return

    typer.echo(f"Run: {summary.run_id} ({summary.status.upper()})")
    typer.echo(f"Target: {summary.base_url} | Duration: {summary.duration_ms}ms")
    typer.echo(f"Scenarios: {len(summary.results)} | Findings: {len(summary.findings)}")
    for finding in summary.findings:
        typer.echo(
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
        typer.echo(summary.model_dump_json(indent=2))
        return

    typer.echo(f"Run: {summary.run_id} ({summary.status.upper()})")
    typer.echo(f"Target: {summary.base_url} | Duration: {summary.duration_ms}ms")
    typer.echo(f"Scenarios: {len(summary.results)} | Findings: {len(summary.findings)}")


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
    typer.echo(f"Pruned {len(deleted)} old run(s) (kept newest {retention}).")
