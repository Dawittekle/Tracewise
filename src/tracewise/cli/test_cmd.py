"""`tracewise test` CLI command for executing deterministic scenarios."""

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from tracewise.cli.console import emit_json, get_console_context
from tracewise.cli.progress import trace_status
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import EXIT_FAILURE, ConfigError
from tracewise.core.target_policy import TargetScope
from tracewise.orchestration.approval import enforce_approval
from tracewise.orchestration.runner import execute_scenarios, generate_run_id
from tracewise.reporting.models import write_reports
from tracewise.scenarios.repository import load_scenarios_from_path
from tracewise.storage.repository import RunRepository


def _default_scenarios_path(ws_dir: Path) -> Path:
    ws_scenarios = ws_dir / "scenarios"
    if ws_scenarios.exists():
        return ws_scenarios
    return Path("examples/scenarios")


def test_command(
    url: Annotated[
        str | None,
        typer.Option("--url", help="Target base URL to test (defaults to target.base_url)."),
    ] = None,
    scenarios: Annotated[
        Path | None,
        typer.Option(
            "--scenarios",
            "-s",
            help=(
                "Scenario file or directory "
                "(defaults to .tracewise/scenarios or examples/scenarios)."
            ),
        ),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    workers: Annotated[
        int | None,
        typer.Option("--workers", min=1, max=8, help="Concurrent browser contexts (1..8)."),
    ] = None,
    approve_risky: Annotated[
        bool,
        typer.Option("--approve-risky", help="Approve medium/high-risk scenario steps."),
    ] = False,
    allow_private_networks: Annotated[
        bool,
        typer.Option(
            "--allow-private-networks",
            help="Allow RFC1918/Compose/host-gateway target IPs.",
        ),
    ] = False,
    confirm_authorized: Annotated[
        bool,
        typer.Option(
            "--confirm-authorized",
            help="Confirm explicit authorization for remote public targets.",
        ),
    ] = False,
    no_traces: Annotated[
        bool,
        typer.Option("--no-traces", help="Disable Playwright trace zip capture."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit RunSummary JSON to stdout."),
    ] = False,
) -> None:
    """Execute validated scenarios in isolated Playwright browser contexts."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)

    target_url = url or cfg.target.base_url
    if not target_url:
        raise ConfigError(
            "No target URL provided.",
            hint="Pass --url http://localhost:8000 or set target.base_url via `tracewise init`.",
        )

    scope = TargetScope.from_base_url(
        target_url,
        allowed_origins=cfg.target.allowed_origins or None,
        environment=cfg.target.environment,
        allow_private_networks=allow_private_networks or cfg.target.allow_private_networks,
        allow_remote_confirmed=confirm_authorized,
    )

    target_scenarios = scenarios or _default_scenarios_path(ws_dir)
    loaded = load_scenarios_from_path(
        target_scenarios,
        max_actions=cfg.execution.max_actions_per_scenario,
        scope=scope,
    )
    scenario_objs = [sc for _, sc in loaded]

    enforce_approval(scenario_objs, approve_risky=approve_risky, scope=scope)

    run_id = generate_run_id()
    artifact_dir = (ws_dir / "runs" / run_id).resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)

    ctx = get_console_context(json_output=json_output)
    with trace_status(
        f"Executing {len(scenario_objs)} scenario(s)…", ctx=ctx, json_output=json_output
    ) as status:
        summary = asyncio.run(
            execute_scenarios(
                scenario_objs,
                base_url=target_url,
                scope=scope,
                run_id=run_id,
                workers=workers or cfg.execution.workers,
                max_scenarios=cfg.execution.max_scenarios,
                action_timeout_ms=cfg.execution.action_timeout_ms,
                scenario_timeout_seconds=cfg.execution.scenario_timeout_seconds,
                headless=cfg.execution.headless,
                artifact_dir=artifact_dir,
                include_screenshots=cfg.report.include_screenshots,
                include_traces=False if no_traces else cfg.report.include_traces,
                on_progress=status.update,
            )
        )
        status.update("Saving run history and reports…")
        RunRepository(ws_dir).save_run(summary, scenarios=scenario_objs)
        write_reports(summary, artifact_dir, cfg.report.formats)

    if json_output:
        emit_json(summary.model_dump_json(indent=2))
    elif not ctx.quiet:
        passed = sum(1 for r in summary.results if r.status == "passed")
        status_style = "success" if summary.status == "passed" else "error"
        ctx.out.print(
            f"Run [command]{summary.run_id}[/command]: "
            f"[{status_style}]{summary.status.upper()}[/{status_style}] "
            f"({passed}/{len(summary.results)} scenarios passed, {summary.duration_ms}ms)"
        )
        for res in summary.results:
            res_style = "success" if res.status == "passed" else "error"
            ctx.out.print(
                f"  - {res.scenario_id}: [{res_style}]{res.status}[/{res_style}] "
                f"({res.duration_ms}ms)"
            )
        if summary.findings:
            ctx.out.print(f"[warning]Findings ({len(summary.findings)}):[/warning]")
            for finding in summary.findings:
                ctx.out.print(
                    f"  - [{finding.severity.upper()}/{finding.status}] "
                    f"{finding.id}: {finding.title} (x{finding.occurrence_count})"
                )
        ctx.out.print(f"[muted]Artifacts:[/muted] [path]{artifact_dir}[/path]")

    if summary.status != "passed":
        raise typer.Exit(code=EXIT_FAILURE)
