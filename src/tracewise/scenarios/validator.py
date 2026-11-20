"""Scenario loader and safety validator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml
from pydantic import ValidationError as PydanticValidationError

from tracewise.core.errors import TargetPolicyError, ValidationError
from tracewise.core.scenario import AssertUrlStep, NavigateStep, Scenario
from tracewise.core.target_policy import (
    DnsResolver,
    TargetScope,
    normalize_url,
    validate_navigation_request,
)

DANGEROUS_URL_PREFIXES = ("javascript:", "data:", "vbscript:", "file:", "ftp:", "ws:", "wss:")


def parse_scenario_text(raw_text: str, *, suffix: str = ".json") -> Scenario:
    """Parse JSON or YAML text into a schema-validated Scenario."""
    ext = suffix.lower()
    data: Any
    if ext in {".yaml", ".yml"}:
        try:
            data = yaml.safe_load(raw_text)
        except yaml.YAMLError as exc:
            raise ValidationError(
                f"Invalid scenario YAML syntax: {exc}",
                hint="Fix the YAML syntax or use JSON.",
            ) from exc
    else:
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"Invalid scenario JSON syntax at line {exc.lineno}, col {exc.colno}: {exc.msg}",
                hint="Check JSON formatting and commas/quotes.",
            ) from exc

    if not isinstance(data, dict):
        raise ValidationError(
            "Scenario root must be a JSON/YAML object.",
            hint="Wrap scenario fields (schema_version, id, name, steps) in an object.",
        )

    try:
        return Scenario.model_validate(data)
    except PydanticValidationError as exc:
        raise ValidationError(
            f"Scenario schema validation failed: {exc}",
            hint="Verify schema_version == 1, allowed actions, and required step fields.",
        ) from exc


def _validate_navigate_target(
    target: str,
    *,
    step_index: int,
    scope: TargetScope | None,
    resolver: DnsResolver | None,
) -> None:
    cleaned = target.strip()
    lowered = cleaned.lower()
    if lowered.startswith("//") or lowered.startswith(DANGEROUS_URL_PREFIXES):
        raise ValidationError(
            f"Step {step_index}: unsafe navigate target '{target}'.",
            hint="Use a relative path starting with '/' or an authorized http(s) URL.",
        )

    if cleaned.startswith("/"):
        return

    parsed = urlparse(cleaned)
    if not parsed.scheme:
        raise ValidationError(
            f"Step {step_index}: navigate target '{target}' must start with '/' or http(s)://.",
            hint="Prefix relative routes with '/'.",
        )

    try:
        if scope is not None:
            validate_navigation_request(cleaned, scope, resolver=resolver)
        else:
            normalize_url(cleaned)
    except TargetPolicyError as exc:
        raise ValidationError(
            f"Step {step_index}: navigate target rejected by target policy: {exc.message}",
            hint=exc.hint,
        ) from exc


def validate_scenario(
    scenario: Scenario,
    *,
    max_actions: int = 30,
    scope: TargetScope | None = None,
    resolver: DnsResolver | None = None,
) -> Scenario:
    """Validate runtime bounds and target safety for a parsed Scenario."""
    if len(scenario.steps) > max_actions:
        raise ValidationError(
            f"Scenario '{scenario.id}' has {len(scenario.steps)} steps, "
            f"exceeding max_actions_per_scenario ({max_actions}).",
            hint=(
                "Split the scenario or raise execution.max_actions_per_scenario within ceiling 50."
            ),
        )

    for idx, step in enumerate(scenario.steps, start=1):
        if isinstance(step, NavigateStep):
            _validate_navigate_target(
                step.target,
                step_index=idx,
                scope=scope,
                resolver=resolver,
            )
        elif isinstance(step, AssertUrlStep):
            lowered = step.expected.strip().lower()
            if lowered.startswith(DANGEROUS_URL_PREFIXES):
                raise ValidationError(
                    f"Step {idx}: unsafe scheme in assert_url expected value '{step.expected}'."
                )

    return scenario


def load_scenario_file(
    path: Path,
    *,
    max_actions: int = 30,
    scope: TargetScope | None = None,
    resolver: DnsResolver | None = None,
) -> Scenario:
    """Load, parse, and validate a scenario file (.json, .yaml, .yml)."""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(f"Unable to read scenario file '{path}': {exc}") from exc

    scenario = parse_scenario_text(raw_text, suffix=path.suffix)
    return validate_scenario(scenario, max_actions=max_actions, scope=scope, resolver=resolver)
