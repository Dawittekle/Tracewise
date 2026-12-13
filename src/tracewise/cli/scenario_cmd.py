"""`tracewise scenario` CLI subcommands (`validate`, `list`, `show`)."""

import json
from pathlib import Path
from typing import Annotated

import typer
from rich import box
from rich.table import Table

from tracewise.cli.console import emit_json, get_console_context
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.target_policy import TargetScope
from tracewise.scenarios.repository import find_scenario, load_scenarios_from_path

scenario_app = typer.Typer(
    name="scenario",
    help="Validate, list, and inspect deterministic test scenarios.",
    no_args_is_help=True,
)


def _default_scenarios_dir(workspace: Path | None) -> Path:
    ws_dir = resolve_workspace_dir(workspace)
    ws_scenarios = ws_dir / "scenarios"
    if ws_scenarios.exists():
        return ws_scenarios
    return Path("examples/scenarios")


@scenario_app.command("validate")
def validate_cmd(
    path: Annotated[
        Path,
        typer.Argument(help="Scenario file or directory to validate."),
    ],
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option("--base-url", help="Optional target URL for origin validation."),
    ] = None,
) -> None:
    """Validate one scenario file or a directory of scenarios."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)

    target_url = base_url or cfg.target.base_url
    scope = (
        TargetScope.from_base_url(
            target_url,
            allowed_origins=cfg.target.allowed_origins or None,
            environment=cfg.target.environment,
            allow_private_networks=cfg.target.allow_private_networks,
        )
        if target_url
        else None
    )

    loaded = load_scenarios_from_path(
        path,
        max_actions=cfg.execution.max_actions_per_scenario,
        scope=scope,
    )
    ctx = get_console_context()
    if not ctx.quiet:
        for file_path, scenario in loaded:
            ctx.out.print(
                f"[success][OK][/success] [command]{scenario.id}[/command] "
                f"({len(scenario.steps)} steps, risk={scenario.risk}) <- [path]{file_path}[/path]"
            )


@scenario_app.command("list")
def list_cmd(
    scenarios_dir: Annotated[
        Path | None,
        typer.Option("--dir", "-d", help="Directory containing scenario files."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit scenario list as JSON."),
    ] = False,
) -> None:
    """List valid scenarios in a directory."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)
    target_dir = scenarios_dir or _default_scenarios_dir(workspace)

    loaded = load_scenarios_from_path(
        target_dir,
        max_actions=cfg.execution.max_actions_per_scenario,
    )

    if json_output:
        payload = [
            {
                "id": sc.id,
                "name": sc.name,
                "risk": sc.risk,
                "requires_approval": sc.requires_approval,
                "steps": len(sc.steps),
                "path": str(fp),
            }
            for fp, sc in loaded
        ]
        emit_json(json.dumps(payload, indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("ID", style="command", no_wrap=True)
    table.add_column("Risk", no_wrap=True)
    table.add_column("Approval", no_wrap=True)
    table.add_column("Steps", justify="right", no_wrap=True)
    table.add_column("Name")
    table.add_column("Path", style="path")
    for fp, sc in loaded:
        approval = "approval-required" if sc.requires_approval else "auto"
        table.add_row(sc.id, sc.risk, approval, str(len(sc.steps)), sc.name, str(fp))
    ctx.out.print(table)


@scenario_app.command("show")
def show_cmd(
    identifier: Annotated[
        str,
        typer.Argument(help="Scenario ID or file path."),
    ],
    scenarios_dir: Annotated[
        Path | None,
        typer.Option("--dir", "-d", help="Directory searched when identifier is an ID."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit full Scenario JSON."),
    ] = False,
) -> None:
    """Display details of a single scenario."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)
    target_dir = scenarios_dir or _default_scenarios_dir(workspace)

    file_path, scenario = find_scenario(
        identifier,
        search_dir=target_dir,
        max_actions=cfg.execution.max_actions_per_scenario,
    )

    if json_output:
        emit_json(scenario.model_dump_json(indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    ctx.out.print(f"ID: [command]{scenario.id}[/command]")
    ctx.out.print(f"Name: {scenario.name}")
    ctx.out.print(f"File: [path]{file_path}[/path]")
    ctx.out.print(f"Risk: {scenario.risk} (requires_approval={scenario.requires_approval})")
    if scenario.goal:
        ctx.out.print(f"Goal: {scenario.goal}")
    ctx.out.print(f"Steps ({len(scenario.steps)}):")
    for idx, step in enumerate(scenario.steps, start=1):
        ctx.out.print(f"  {idx}. {step.model_dump(exclude_none=True)}")
