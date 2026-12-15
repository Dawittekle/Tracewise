"""Behavioral user profiles for deterministic AI scenario planning."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from tracewise.core.ai import BehaviorProfileId
from tracewise.core.errors import ValidationError


@dataclass(frozen=True, slots=True)
class ProfileDefinition:
    """Description and planning guidance for a behavioral user persona."""

    profile_id: BehaviorProfileId
    label: str
    guidance: str


PROFILE_CATALOG: dict[BehaviorProfileId, ProfileDefinition] = {
    "first_time_user": ProfileDefinition(
        profile_id="first_time_user",
        label="First-Time User",
        guidance=(
            "Follow primary onboarding navigation, landing pages, help links, and core "
            "discovery flows with expected valid inputs."
        ),
    ),
    "task_focused_user": ProfileDefinition(
        profile_id="task_focused_user",
        label="Task-Focused User",
        guidance=(
            "Complete the primary business workflow directly from entry route to "
            "confirmation state using minimal steps."
        ),
    ),
    "impatient_user": ProfileDefinition(
        profile_id="impatient_user",
        label="Impatient User",
        guidance=(
            "Test rapid navigation, skipping optional fields, and verifying immediate "
            "feedback or validation states without long waits."
        ),
    ),
    "edge_case_user": ProfileDefinition(
        profile_id="edge_case_user",
        label="Edge-Case User",
        guidance=(
            "Probe boundary inputs, empty submissions, missing query states, and "
            "non-happy-path form validation behavior safely."
        ),
    ),
    "returning_user": ProfileDefinition(
        profile_id="returning_user",
        label="Returning User",
        guidance=(
            "Revisit secondary routes, dashboards, filters, and deep links directly "
            "without starting from the root landing page."
        ),
    ),
    "role_restricted_user": ProfileDefinition(
        profile_id="role_restricted_user",
        label="Role-Restricted User",
        guidance=(
            "Verify access boundaries on protected or admin-like routes and confirm "
            "unauthenticated or restricted states render safely."
        ),
    ),
}

ALL_BEHAVIOR_PROFILES: tuple[BehaviorProfileId, ...] = tuple(PROFILE_CATALOG.keys())


def resolve_profiles(raw_profiles: Sequence[str] | None) -> list[BehaviorProfileId]:
    """Validate and deduplicate requested behavioral profile IDs."""
    if not raw_profiles:
        return ["first_time_user", "task_focused_user"]
    resolved: list[BehaviorProfileId] = []
    for raw in raw_profiles:
        key = raw.strip().lower()
        if key not in PROFILE_CATALOG:
            valid = ", ".join(ALL_BEHAVIOR_PROFILES)
            raise ValidationError(
                f"Unknown behavioral profile '{raw}'.",
                hint=f"Valid profiles: {valid}",
            )
        pid = PROFILE_CATALOG[key].profile_id  # type: ignore[index]
        if pid not in resolved:
            resolved.append(pid)
    return resolved


def get_profile_definition(profile_id: BehaviorProfileId) -> ProfileDefinition:
    """Return the ProfileDefinition for `profile_id`."""
    return PROFILE_CATALOG[profile_id]
