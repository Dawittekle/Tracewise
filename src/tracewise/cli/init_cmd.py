"""`tracewise init` CLI command."""

from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

import typer

from tracewise.cli.console import get_console_context
from tracewise.config.loader import dump_config_yaml
from tracewise.config.models import ProjectConfig, TargetConfig, TracewiseConfig
from tracewise.config.workspace import resolve_config_path, resolve_workspace_dir
from tracewise.core.errors import ConfigError


def init_command(
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace",
            "-w",
            help="Workspace directory for Tracewise state (defaults to .tracewise).",
        ),
    ] = None,
    url: Annotated[
        str | None,
        typer.Option(
            "--url",
            help="Optional target base URL (e.g. http://localhost:3000).",
        ),
    ] = None,
    name: Annotated[
        str,
        typer.Option(
            "--name",
            help="Project name stored in config.yaml.",
        ),
    ] = "sample-web-app",
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            help="Overwrite an existing config.yaml.",
        ),
    ] = False,
) -> None:
    """Create a validated local .tracewise/config.yaml without modifying the target app."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg_path = resolve_config_path(workspace=ws_dir)

    if cfg_path.exists() and not force:
        raise ConfigError(
            f"Configuration already exists at '{cfg_path}'.",
            hint="Pass --force to overwrite it.",
        )

    allowed_origins: list[str] = []
    if url is not None:
        parsed = urlparse(url.strip())
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            allowed_origins = [f"{parsed.scheme}://{parsed.netloc}"]

    try:
        config = TracewiseConfig(
            project=ProjectConfig(name=name),
            target=TargetConfig(base_url=url, allowed_origins=allowed_origins),
        )
    except Exception as exc:
        raise ConfigError(f"Invalid initialization parameters: {exc}") from exc

    ws_dir.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(dump_config_yaml(config), encoding="utf-8")
    ctx = get_console_context()
    if not ctx.quiet:
        ctx.out.print(
            f"[success][OK][/success] Initialized Tracewise configuration at "
            f"[path]{cfg_path}[/path]"
        )
