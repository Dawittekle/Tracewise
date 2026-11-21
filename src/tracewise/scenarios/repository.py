"""Safe scenario file discovery and lookup helpers."""

from __future__ import annotations

from pathlib import Path

from tracewise.core.errors import ValidationError
from tracewise.core.scenario import Scenario
from tracewise.core.target_policy import DnsResolver, TargetScope
from tracewise.scenarios.validator import load_scenario_file

SCENARIO_SUFFIXES = frozenset({".json", ".yaml", ".yml"})


def discover_scenario_files(target: Path) -> list[Path]:
    """Return sorted scenario files from a file or directory, preventing symlink escapes."""
    resolved_target = target.expanduser().resolve()
    if not resolved_target.exists():
        raise ValidationError(
            f"Scenario path '{target}' does not exist.",
            hint="Pass a valid scenario file or directory (e.g., examples/scenarios).",
        )

    if resolved_target.is_file():
        if resolved_target.suffix.lower() not in SCENARIO_SUFFIXES:
            raise ValidationError(
                f"Unsupported scenario file extension '{resolved_target.suffix}'.",
                hint="Use .json, .yaml, or .yml scenario files.",
            )
        return [resolved_target]

    if not resolved_target.is_dir():
        raise ValidationError(f"Scenario path '{target}' is neither a file nor a directory.")

    files: list[Path] = []
    for candidate in sorted(resolved_target.iterdir()):
        if candidate.suffix.lower() not in SCENARIO_SUFFIXES:
            continue
        resolved_candidate = candidate.resolve()
        if not resolved_candidate.is_relative_to(resolved_target):
            raise ValidationError(
                f"Scenario file '{candidate.name}' resolves outside '{resolved_target}'.",
                hint="Symlinks pointing outside the scenario directory are not allowed.",
            )
        if resolved_candidate.is_file():
            files.append(resolved_candidate)

    return files


def load_scenarios_from_path(
    target: Path,
    *,
    max_actions: int = 30,
    scope: TargetScope | None = None,
    resolver: DnsResolver | None = None,
) -> list[tuple[Path, Scenario]]:
    """Load and validate all scenario files at a file or directory path."""
    files = discover_scenario_files(target)
    if not files:
        raise ValidationError(
            f"No scenario files (.json, .yaml, .yml) found in '{target}'.",
            hint="Create a scenario file or pass --dir pointing to a scenario directory.",
        )

    loaded: list[tuple[Path, Scenario]] = []
    for file_path in files:
        scenario = load_scenario_file(
            file_path,
            max_actions=max_actions,
            scope=scope,
            resolver=resolver,
        )
        loaded.append((file_path, scenario))
    return loaded


def find_scenario(
    identifier: str,
    *,
    search_dir: Path,
    max_actions: int = 30,
    scope: TargetScope | None = None,
) -> tuple[Path, Scenario]:
    """Find a scenario by file path or by scenario ID inside search_dir."""
    as_path = Path(identifier).expanduser()
    if as_path.exists() and as_path.is_file():
        resolved = as_path.resolve()
        return resolved, load_scenario_file(resolved, max_actions=max_actions, scope=scope)

    for file_path, scenario in load_scenarios_from_path(
        search_dir,
        max_actions=max_actions,
        scope=scope,
    ):
        if scenario.id == identifier:
            return file_path, scenario

    raise ValidationError(
        f"Scenario '{identifier}' not found in '{search_dir}'.",
        hint="Run `tracewise scenario list` to see available scenario IDs.",
    )
