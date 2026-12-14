"""Deterministic scenario conversion, risk calculation, and quarantine validation."""

from __future__ import annotations

import re
from typing import Literal
from urllib.parse import urljoin, urlparse

from tracewise.core.ai import (
    BehaviorProfileId,
    CandidatePlan,
    ProposedScenarioItem,
    ProposedScenarioResponse,
    ProviderId,
    RejectedProposal,
    SanitizedAppModel,
)
from tracewise.core.errors import TargetPolicyError, ValidationError
from tracewise.core.scenario import (
    CheckStep,
    ClickStep,
    FillStep,
    NavigateStep,
    Scenario,
    ScenarioStep,
    SelectStep,
    UncheckStep,
)
from tracewise.core.target_policy import TargetScope
from tracewise.scenarios.validator import validate_scenario

_DESTRUCTIVE_KEYWORDS = frozenset(
    {
        "delete",
        "remove",
        "reset",
        "drop",
        "destroy",
        "purge",
        "revoke",
        "terminate",
        "checkout",
        "purchase",
        "pay",
        "billing",
    }
)
_MUTATING_STEP_TYPES = (FillStep, SelectStep, CheckStep, UncheckStep)
_INTERACTIVE_BUTTON_RE = re.compile(
    r"\b(submit|save|create|update|confirm|send|post|login|sign\s*in|register|pay|buy)\b",
    re.IGNORECASE,
)


def compute_deterministic_risk(item: ProposedScenarioItem) -> Literal["low", "medium", "high"]:
    """Compute Scenario risk deterministically from step actions and target labels."""
    text_fragments = [item.name.lower(), item.goal.lower()]
    has_mutating = False
    has_interactive_click = False

    for step in item.steps:
        if isinstance(step, _MUTATING_STEP_TYPES):
            has_mutating = True
        if isinstance(step, NavigateStep):
            text_fragments.append(step.target.lower())
        elif isinstance(step, ClickStep):
            has_interactive_click = True
            loc_parts = [
                step.target.role or "",
                step.target.name or "",
                step.target.label or "",
                step.target.text or "",
                step.target.test_id or "",
                step.target.css or "",
            ]
            text_fragments.append(" ".join(loc_parts).lower())

    combined = " ".join(text_fragments)
    if any(kw in combined for kw in _DESTRUCTIVE_KEYWORDS):
        return "high"
    if has_mutating:
        return "medium"
    if has_interactive_click and _INTERACTIVE_BUTTON_RE.search(combined):
        return "medium"
    return "low"


def _normalize_step_urls(steps: list[ScenarioStep], *, base_origin: str) -> list[ScenarioStep]:
    normalized: list[ScenarioStep] = []
    for step in steps:
        if isinstance(step, NavigateStep):
            raw = step.target.strip()
            parsed = urlparse(raw)
            if not parsed.scheme and raw.startswith("/"):
                resolved = urljoin(base_origin.rstrip("/") + "/", raw.lstrip("/"))
                normalized.append(step.model_copy(update={"target": resolved}))
                continue
        normalized.append(step)
    return normalized


def transform_and_validate_plan(
    *,
    proposed: ProposedScenarioResponse,
    plan_id: str,
    provider: ProviderId,
    model_id: str,
    prompt_template_version: str,
    app_model_sha256: str,
    sanitized_app: SanitizedAppModel,
    goal: str,
    profiles: list[BehaviorProfileId],
    usage_request_ids: list[str],
    max_actions_per_scenario: int = 30,
    scope: TargetScope | None = None,
    existing_scenario_ids: set[str] | None = None,
) -> CandidatePlan:
    """Convert raw LLM scenario proposals into a validated, non-executable CandidatePlan."""
    accepted: list[Scenario] = []
    rejected: list[RejectedProposal] = []
    coverage_notes = list(proposed.coverage_notes)
    seen_ids = set(existing_scenario_ids or ())
    discovered_paths = {route.path for route in sanitized_app.routes}

    effective_scope = scope or TargetScope(
        base_origin=sanitized_app.base_origin,
        allowed_origins=frozenset({sanitized_app.base_origin}),
        allow_private_networks=True,
    )

    for item in proposed.scenarios:
        if item.id in seen_ids:
            rejected.append(
                RejectedProposal(
                    scenario_id=item.id,
                    name=item.name,
                    reason=f"Duplicate scenario id '{item.id}' already exists.",
                    code="duplicate_id",
                )
            )
            continue

        norm_steps = _normalize_step_urls(item.steps, base_origin=sanitized_app.base_origin)
        risk = compute_deterministic_risk(item)
        scenario = Scenario(
            schema_version=1,
            id=item.id,
            name=item.name,
            goal=item.goal,
            preconditions=list(item.preconditions),
            risk=risk,
            requires_approval=risk in {"medium", "high"},
            tags=["ai-draft", item.profile],
            steps=norm_steps,
            metadata={
                "source": "ai_draft",
                "plan_id": plan_id,
                "provider": provider,
                "model_id": model_id,
                "profile": item.profile,
                "rationale": item.rationale[:240],
            },
        )

        try:
            validate_scenario(
                scenario,
                max_actions=max_actions_per_scenario,
                scope=effective_scope,
            )
        except (ValidationError, TargetPolicyError) as exc:
            rejected.append(
                RejectedProposal(
                    scenario_id=item.id,
                    name=item.name,
                    reason=exc.message,
                    code="safety_rejected",
                )
            )
            continue

        # Grounding check: note any navigate paths not present in SanitizedAppModel.
        for step in scenario.steps:
            if isinstance(step, NavigateStep):
                nav_path = urlparse(step.target).path or "/"
                if discovered_paths and nav_path not in discovered_paths:
                    note = (
                        f"Scenario '{scenario.id}' references extrapolated route '{nav_path}' "
                        "not present in SanitizedAppModel."
                    )
                    if note not in coverage_notes:
                        coverage_notes.append(note)

        seen_ids.add(scenario.id)
        accepted.append(scenario)

    return CandidatePlan(
        plan_id=plan_id,
        provider=provider,
        model_id=model_id,
        prompt_template_version=prompt_template_version,
        app_model_sha256=app_model_sha256,
        base_origin=sanitized_app.base_origin,
        goal=goal,
        profiles=profiles,
        scenarios=accepted,
        rejected_scenarios=rejected,
        assumptions=list(proposed.assumptions),
        coverage_notes=coverage_notes,
        usage_request_ids=list(usage_request_ids),
    )
