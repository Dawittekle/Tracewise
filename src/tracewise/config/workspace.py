"""Workspace and configuration path resolution."""

import os
from pathlib import Path

DEFAULT_WORKSPACE_DIRNAME = ".tracewise"
DEFAULT_CONFIG_FILENAME = "config.yaml"
WORKSPACE_ENV_VAR = "TRACEWISE_WORKSPACE"


def resolve_workspace_dir(
    workspace: Path | None = None,
    *,
    cwd: Path | None = None,
) -> Path:
    """Resolve the Tracewise workspace directory.

    Precedence: explicit argument > TRACEWISE_WORKSPACE env var > <cwd>/.tracewise.
    """
    if workspace is not None:
        return workspace.expanduser().resolve()

    env_workspace = os.environ.get(WORKSPACE_ENV_VAR)
    if env_workspace:
        return Path(env_workspace).expanduser().resolve()

    base = cwd if cwd is not None else Path.cwd()
    return (base / DEFAULT_WORKSPACE_DIRNAME).resolve()


def resolve_config_path(
    *,
    config_path: Path | None = None,
    workspace: Path | None = None,
    cwd: Path | None = None,
) -> Path:
    """Resolve the configuration YAML path."""
    if config_path is not None:
        return config_path.expanduser().resolve()
    return resolve_workspace_dir(workspace, cwd=cwd) / DEFAULT_CONFIG_FILENAME
