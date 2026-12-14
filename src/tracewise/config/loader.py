"""Configuration loader enforcing precedence and secret-free YAML rules."""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError as PydanticValidationError

from tracewise.config.models import TracewiseConfig
from tracewise.config.workspace import resolve_config_path
from tracewise.core.errors import ConfigError

FORBIDDEN_SECRET_KEYS = frozenset(
    {
        "api_key",
        "apikey",
        "password",
        "passwd",
        "secret",
        "token",
        "access_token",
        "authorization",
    }
)

ENV_FIELD_MAP: dict[str, tuple[str, str, type[Any]]] = {
    "TRACEWISE_TARGET_BASE_URL": ("target", "base_url", str),
    "TRACEWISE_TARGET_ENVIRONMENT": ("target", "environment", str),
    "TRACEWISE_TARGET_ALLOW_PRIVATE_NETWORKS": ("target", "allow_private_networks", bool),
    "TRACEWISE_DISCOVERY_MAX_ROUTES": ("discovery", "max_routes", int),
    "TRACEWISE_DISCOVERY_MAX_DEPTH": ("discovery", "max_depth", int),
    "TRACEWISE_EXECUTION_HEADLESS": ("execution", "headless", bool),
    "TRACEWISE_EXECUTION_WORKERS": ("execution", "workers", int),
    "TRACEWISE_EXECUTION_MAX_SCENARIOS": ("execution", "max_scenarios", int),
    "TRACEWISE_EXECUTION_ACTION_TIMEOUT_MS": ("execution", "action_timeout_ms", int),
    "TRACEWISE_EXECUTION_SCENARIO_TIMEOUT_SECONDS": (
        "execution",
        "scenario_timeout_seconds",
        int,
    ),
    "TRACEWISE_REPORT_INCLUDE_TRACES": ("report", "include_traces", bool),
    "TRACEWISE_REPORT_RETENTION_RUNS": ("report", "retention_runs", int),
}


def _parse_bool(raw: str, env_name: str) -> bool:
    lowered = raw.strip().lower()
    if lowered in {"1", "true", "yes", "on"}:
        return True
    if lowered in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(
        f"Invalid boolean value '{raw}' for environment variable {env_name}.",
        hint="Use true/false or 1/0.",
    )


def _parse_int(raw: str, env_name: str) -> int:
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigError(
            f"Invalid integer value '{raw}' for environment variable {env_name}.",
            hint="Provide a valid whole number.",
        ) from exc


FORBIDDEN_SECRET_SUFFIXES = (
    "_api_key",
    "_apikey",
    "_secret",
    "_token",
    "_password",
    "_passwd",
)


def _scan_forbidden_keys(data: Any, prefix: str = "") -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            key_str = str(key)
            lowered = key_str.lower()
            full_key = f"{prefix}.{key_str}" if prefix else key_str
            if lowered in FORBIDDEN_SECRET_KEYS or lowered.endswith(FORBIDDEN_SECRET_SUFFIXES):
                raise ConfigError(
                    f"Forbidden secret-like key '{full_key}' found in config.yaml.",
                    hint=(
                        "Secrets do not belong in configuration files; "
                        "use environment variables or OS keyring."
                    ),
                )
            _scan_forbidden_keys(value, full_key)
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            _scan_forbidden_keys(item, f"{prefix}[{idx}]")


def _deep_merge(base: dict[str, Any], updates: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in updates.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_yaml_config(path: Path) -> dict[str, Any]:
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(
            f"Unable to read configuration file '{path}': {exc}",
            hint="Verify file permissions or pass --config.",
        ) from exc

    try:
        loaded = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ConfigError(
            f"Invalid YAML syntax in '{path}': {exc}",
            hint="Fix the YAML syntax or regenerate with `tracewise init --force`.",
        ) from exc

    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ConfigError(
            f"Configuration file '{path}' must contain a YAML mapping at the top level.",
            hint="Run `tracewise init` to inspect a valid configuration structure.",
        )

    _scan_forbidden_keys(loaded)
    return loaded


def _read_env_overrides(environ: Mapping[str, str]) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for env_name, (section, field_name, field_type) in ENV_FIELD_MAP.items():
        if env_name not in environ:
            continue
        raw_val = environ[env_name]
        if field_type is bool:
            parsed: Any = _parse_bool(raw_val, env_name)
        elif field_type is int:
            parsed = _parse_int(raw_val, env_name)
        else:
            parsed = raw_val.strip()
        overrides.setdefault(section, {})[field_name] = parsed
    return overrides


def load_config(
    *,
    config_path: Path | None = None,
    workspace: Path | None = None,
    cwd: Path | None = None,
    environ: Mapping[str, str] | None = None,
    cli_overrides: Mapping[str, Any] | None = None,
) -> TracewiseConfig:
    """Load and validate Tracewise configuration.

    Precedence: cli_overrides > TRACEWISE_* env vars > YAML file > built-in defaults.
    """
    resolved_config = resolve_config_path(config_path=config_path, workspace=workspace, cwd=cwd)

    merged: dict[str, Any] = {}
    if config_path is not None and not resolved_config.exists():
        raise ConfigError(
            f"Configuration file '{resolved_config}' does not exist.",
            hint="Check the --config path or run `tracewise init`.",
        )

    if resolved_config.exists():
        merged = _deep_merge(merged, _read_yaml_config(resolved_config))

    env_source = environ if environ is not None else os.environ
    merged = _deep_merge(merged, _read_env_overrides(env_source))

    if cli_overrides:
        merged = _deep_merge(merged, cli_overrides)

    try:
        return TracewiseConfig.model_validate(merged)
    except PydanticValidationError as exc:
        raise ConfigError(
            f"Invalid configuration: {exc}",
            hint="Check field names, types, and limits in docs/specifications/configuration.md.",
        ) from exc


def dump_config_yaml(config: TracewiseConfig) -> str:
    """Serialize a validated TracewiseConfig to clean YAML."""
    payload = config.model_dump(mode="json")
    return yaml.safe_dump(payload, sort_keys=False)
