"""`tracewise replay` CLI command for re-running saved scenarios."""

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from tracewise.cli.console import emit_json, get_console_context
from tracewise.cli.progress import trace_status
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import EXIT_FAILURE
from tracewise.core.target_policy import TargetScope
from tracewise.orchestration.approval import enforce_approval
from tracewise.orchestration.runner import execute_scenarios, generate_run_id
from tracewise.scenarios.validator import validate_scenario
from tracewise.storage.repository import RunRepository


def replay_command(
    identifier: Annotated[
        str,
        typer.Argument(help="Recorded run_id or scenario_id to replay."),
    ],
    url: Annotated[
        str | None,
        typer.Option("--url", help="Override target URL (defaults to recorded base_url)."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    approve_risky: Annotated[
        bool,
        typer.Option("--approve-risky", help="Approve medium/high-risk scenario steps."),
    ] = False,
    allow_private_networks: Annotated[
        bool,
        typer.Option("--allow-private-networks", help="Allow private/Compose target IPs."),
    ] = False,
    confirm_authorized: Annotated[
        bool,
        typer.Option("--confirm-authorized", help="Confirm remote target authorization."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit RunSummary JSON to stdout."),
    ] = False,
) -> None:
    """Re-validate and replay a previously recorded run or scenario."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)
    repo = RunRepository(ws_dir)

    recorded_url, source_run_id, scenarios = repo.get_replay_scenarios(identifier)
    target_url = url or recorded_url

    scope = TargetScope.from_base_url(
        target_url,
        allowed_origins=cfg.target.allowed_origins or None,
        environment=cfg.target.environment,
        allow_private_networks=allow_private_networks or cfg.target.allow_private_networks,
        allow_remote_confirmed=confirm_authorized,
    )

    validated = [
        validate_scenario(
            sc,
            max_actions=cfg.execution.max_actions_per_scenario,
            scope=scope,
        )
        for sc in scenarios
    ]
    enforce_approval(validated, approve_risky=approve_risky, scope=scope)

    new_run_id = generate_run_id()
    artifact_dir = (ws_dir / "runs" / new_run_id).resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)

    ctx = get_console_context(json_output=json_output)
    with trace_status(f"Replaying {source_run_id}…", ctx=ctx, json_output=json_output) as status:
        summary = asyncio.run(
            execute_scenarios(
                validated,
                base_url=target_url,
                scope=scope,
                run_id=new_run_id,
                workers=1,
                max_scenarios=cfg.execution.max_scenarios,
                action_timeout_ms=cfg.execution.action_timeout_ms,
                scenario_timeout_seconds=cfg.execution.scenario_timeout_seconds,
                headless=cfg.execution.headless,
                artifact_dir=artifact_dir,
                include_screenshots=cfg.report.include_screenshots,
                include_traces=cfg.report.include_traces,
                on_progress=status.update,
            )
        )
    repo.save_run(summary, scenarios=validated)

    if json_output:
        emit_json(summary.model_dump_json(indent=2))
    elif not ctx.quiet:
        status_style = "success" if summary.status == "passed" else "error"
        ctx.out.print(
            f"Replayed from [command]{source_run_id}[/command] -> "
            f"[command]{summary.run_id}[/command]: "
            f"[{status_style}]{summary.status.upper()}[/{status_style}] "
            f"({len(summary.results)} scenario(s))"
        )

    if summary.status != "passed":
        raise typer.Exit(code=EXIT_FAILURE)
