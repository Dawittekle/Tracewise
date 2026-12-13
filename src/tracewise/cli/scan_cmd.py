"""`tracewise scan` CLI command for read-only application discovery."""

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from tracewise.cli.console import emit_json, get_console_context
from tracewise.cli.progress import trace_status
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import ConfigError
from tracewise.discovery.crawler import discover_application
from tracewise.storage.repository import RunRepository


def scan_command(
    url: Annotated[
        str | None,
        typer.Option("--url", help="Target base URL to scan (defaults to target.base_url)."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output path for app_model.json."),
    ] = None,
    max_routes: Annotated[
        int | None,
        typer.Option("--max-routes", min=1, max=200, help="Maximum routes to inspect."),
    ] = None,
    max_depth: Annotated[
        int | None,
        typer.Option("--max-depth", min=1, max=10, help="Maximum link depth from base URL."),
    ] = None,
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
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the full ApplicationModel JSON to stdout."),
    ] = False,
) -> None:
    """Inspect a running web application in read-only mode and export app_model.json."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)

    target_url = url or cfg.target.base_url
    if not target_url:
        raise ConfigError(
            "No target URL provided.",
            hint="Pass --url http://localhost:3000 or set target.base_url via `tracewise init`.",
        )

    out_path = (output.expanduser().resolve()) if output else (ws_dir / "app_model.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ctx = get_console_context(json_output=json_output)
    with trace_status("Discovering routes…", ctx=ctx, json_output=json_output) as status:
        model = asyncio.run(
            discover_application(
                base_url=target_url,
                allowed_origins=cfg.target.allowed_origins or None,
                environment=cfg.target.environment,
                allow_private_networks=allow_private_networks or cfg.target.allow_private_networks,
                allow_remote_confirmed=confirm_authorized,
                max_routes=max_routes or cfg.discovery.max_routes,
                max_depth=max_depth or cfg.discovery.max_depth,
                max_navigations=cfg.discovery.max_navigations,
                request_timeout_ms=cfg.discovery.request_timeout_ms,
                headless=cfg.execution.headless,
                on_progress=status.update,
            )
        )

    out_path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
    RunRepository(ws_dir).save_application_model(model)

    if json_output:
        emit_json(model.model_dump_json(indent=2))
        return

    if not ctx.quiet:
        ctx.out.print(
            f"[success]Scan complete:[/success] {model.stats.routes_visited} route(s) visited, "
            f"{len(model.observed_endpoints)} endpoint(s) observed, "
            f"{len(model.warnings)} warning(s)."
        )
        ctx.out.print(f"[muted]Saved ApplicationModel to[/muted] [path]{out_path}[/path]")
