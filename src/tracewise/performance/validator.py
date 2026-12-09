"""LoadProfile parsing and safety policy validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ValidationError as PydanticValidationError

from tracewise.core.errors import PerformanceError, TargetPolicyError
from tracewise.core.performance import LoadProfile
from tracewise.core.target_policy import DnsResolver, TargetScope


def parse_load_profile_text(raw_text: str, *, suffix: str = ".yaml") -> LoadProfile:
    """Parse YAML or JSON text into a schema-validated LoadProfile."""
    ext = suffix.lower()
    data: Any
    if ext in {".yaml", ".yml"}:
        try:
            data = yaml.safe_load(raw_text)
        except yaml.YAMLError as exc:
            raise PerformanceError(f"Invalid load profile YAML syntax: {exc}") from exc
    else:
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise PerformanceError(f"Invalid load profile JSON syntax: {exc}") from exc

    if not isinstance(data, dict):
        raise PerformanceError("Load profile root must be a mapping/object.")

    try:
        return LoadProfile.model_validate(data)
    except PydanticValidationError as exc:
        raise PerformanceError(f"Load profile validation failed: {exc}") from exc


def validate_load_profile(
    profile: LoadProfile,
    *,
    max_vus: int = 50,
    max_duration_seconds: int = 60,
    environment: Literal["local", "staging", "custom"] = "local",
    allow_private_networks: bool = False,
    allow_remote_confirmed: bool = False,
    resolver: DnsResolver | None = None,
) -> tuple[LoadProfile, TargetScope]:
    """Enforce workload ceilings and target origin/IP safety on a LoadProfile."""
    if profile.vus > max_vus:
        raise PerformanceError(
            f"Profile VUs ({profile.vus}) exceed configured max_vus ({max_vus}).",
            hint="Reduce vus or keep within configured performance.max_vus.",
        )
    if profile.duration_seconds > max_duration_seconds:
        raise PerformanceError(
            f"Profile duration ({profile.duration_seconds}s) exceeds "
            f"max_duration_seconds ({max_duration_seconds}s).",
            hint="Reduce duration_seconds within configured limits.",
        )

    try:
        scope = TargetScope.from_base_url(
            profile.target_base_url,
            environment=environment,
            allow_private_networks=allow_private_networks,
            allow_remote_confirmed=allow_remote_confirmed,
            resolver=resolver,
        )
    except TargetPolicyError as exc:
        raise PerformanceError(
            f"Load profile target rejected by safety policy: {exc.message}",
            hint=exc.hint,
        ) from exc

    return profile, scope


def load_and_validate_profile(
    path: Path,
    *,
    max_vus: int = 50,
    max_duration_seconds: int = 60,
    environment: Literal["local", "staging", "custom"] = "local",
    allow_private_networks: bool = False,
    allow_remote_confirmed: bool = False,
    resolver: DnsResolver | None = None,
) -> tuple[LoadProfile, TargetScope]:
    """Load, parse, and validate a LoadProfile file."""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PerformanceError(f"Unable to read load profile '{path}': {exc}") from exc

    profile = parse_load_profile_text(raw_text, suffix=path.suffix)
    return validate_load_profile(
        profile,
        max_vus=max_vus,
        max_duration_seconds=max_duration_seconds,
        environment=environment,
        allow_private_networks=allow_private_networks,
        allow_remote_confirmed=allow_remote_confirmed,
        resolver=resolver,
    )
