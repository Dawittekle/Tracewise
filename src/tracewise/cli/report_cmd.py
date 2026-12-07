"""`tracewise report` CLI command for generating offline HTML, JSON, and Markdown reports."""

from pathlib import Path
from typing import Annotated, Literal

import typer

from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.reporting.models import ReportFormat, write_reports
from tracewise.storage.repository import RunRepository

FormatOption = Literal["html", "json", "markdown", "all"]


def report_command(
    run_id: Annotated[
        str | None,
        typer.Option("--run", help="Run ID to render (defaults to latest run)."),
    ] = None,
    latest: Annotated[
        bool,
        typer.Option("--latest", help="Render the most recent recorded run (default)."),
    ] = True,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    report_format: Annotated[
        FormatOption,
        typer.Option("--format", "-f", help="Report format: html, json, markdown, or all."),
    ] = "all",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory (defaults to run artifact dir)."),
    ] = None,
) -> None:
    """Generate offline HTML, JSON, and Markdown reports from persisted run history."""
    ws_dir = resolve_workspace_dir(workspace)
    _ = load_config(workspace=ws_dir)
    repo = RunRepository(ws_dir)

    summary = repo.get_run(run_id) if run_id is not None else repo.get_latest_run()
    _ = latest  # Retained for explicit CLI ergonomics (`tracewise report --latest`).
    perf_runs = repo.list_load_runs(limit=5)

    formats: list[ReportFormat] = (
        ["html", "json", "markdown"] if report_format == "all" else [report_format]
    )
    default_dir = (
        Path(summary.artifact_dir) if summary.artifact_dir else (ws_dir / "runs" / summary.run_id)
    )
    out_dir = output.expanduser().resolve() if output is not None else default_dir

    written = write_reports(summary, out_dir, formats, performance_runs=perf_runs)
    typer.echo(f"Generated reports for {summary.run_id} in {out_dir}:")
    for label, path in written.items():
        typer.echo(f"  - {label}: {path}")
