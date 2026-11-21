"""`tracewise scenario` CLI subcommands (`validate`, `list`, `show`)."""

import json
from pathlib import Path
from typing import Annotated

import typer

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
    for file_path, scenario in loaded:
        typer.echo(
            f"[OK] {scenario.id} ({len(scenario.steps)} steps, risk={scenario.risk}) <- {file_path}"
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
        typer.echo(json.dumps(payload, indent=2))
        return

    for fp, sc in loaded:
        approval = "approval-required" if sc.requires_approval else "auto"
        typer.echo(f"{sc.id}\t[{sc.risk}, {approval}, {len(sc.steps)} steps]\t{sc.name} ({fp})")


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
        typer.echo(scenario.model_dump_json(indent=2))
        return

    typer.echo(f"ID: {scenario.id}")
    typer.echo(f"Name: {scenario.name}")
    typer.echo(f"File: {file_path}")
    typer.echo(f"Risk: {scenario.risk} (requires_approval={scenario.requires_approval})")
    if scenario.goal:
        typer.echo(f"Goal: {scenario.goal}")
    typer.echo(f"Steps ({len(scenario.steps)}):")
    for idx, step in enumerate(scenario.steps, start=1):
        typer.echo(f"  {idx}. {step.model_dump(exclude_none=True)}")
