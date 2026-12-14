"""Offline preview, consent gate, and bounded AI scenario planner."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tracewise.core.ai import (
    BehaviorProfileId,
    CandidatePlan,
    LLMUsageRecord,
    ProposedScenarioResponse,
    ProviderId,
    SanitizedAppModel,
)
from tracewise.core.application_model import ApplicationModel
from tracewise.core.errors import ConsentRequiredError, ProviderError
from tracewise.core.target_policy import TargetScope
from tracewise.credentials.resolver import resolve_credential
from tracewise.llm.adapters import build_provider_json_schema, get_provider_adapter
from tracewise.llm.budget import evaluate_preflight_budget
from tracewise.llm.protocol import LLMProvider, ProviderRequest
from tracewise.llm.registry import get_provider_privacy_notice, resolve_pinned_model
from tracewise.llm.usage import invoke_and_record_usage
from tracewise.planning.projection import project_application_model
from tracewise.planning.prompts import PLAN_PROMPT_VERSION, build_planning_prompts
from tracewise.planning.repository import PlanRepository
from tracewise.planning.validator import transform_and_validate_plan
from tracewise.storage.repository import RunRepository

PROVIDER_OUTBOUND_HOSTS: dict[ProviderId, str] = {
    "openai": "https://api.openai.com",
    "anthropic": "https://api.anthropic.com",
    "gemini": "https://generativelanguage.googleapis.com",
}

EXCLUDED_DATA_SUMMARY: tuple[str, ...] = (
    "cookies, Authorization headers, localStorage/sessionStorage",
    "raw HTTP request/response bodies, form values, passwords",
    "screenshots, Playwright .zip traces, console/error stack traces",
    "URL query strings, fragments, userinfo, DiscoveryWarnings",
    "emails, phone numbers, API keys/tokens (scrubbed)",
)


@dataclass(frozen=True, slots=True)
class PlanningPreview:
    """Zero-network inspection summary shown before consent or in --preview mode."""

    provider: ProviderId
    model_id: str
    outbound_host: str
    privacy_notice: str
    excluded_summary: tuple[str, ...]
    estimated_input_tokens: int
    max_output_tokens: int
    estimated_cost_label: str
    payload_sha256: str
    prompt_template_version: str
    sanitized_app: SanitizedAppModel
    system_prompt: str
    user_prompt: str


def build_planning_preview(
    *,
    app_model: ApplicationModel,
    provider: ProviderId,
    model_id: str | None,
    goal: str,
    profiles: Sequence[BehaviorProfileId],
    max_routes: int = 25,
    max_output_tokens: int = 4096,
    exclude_routes: Sequence[str] = (),
    exclude_endpoints: bool = False,
    exclude_headings: bool = False,
) -> PlanningPreview:
    """Build a zero-network, zero-credential preview of the outbound planning payload."""
    cap = resolve_pinned_model(provider, model_id)
    capped_output = min(max_output_tokens, cap.max_output_tokens)
    sanitized_app, payload_sha256 = project_application_model(
        app_model,
        max_routes=max_routes,
        exclude_routes=exclude_routes,
        exclude_endpoints=exclude_endpoints,
        exclude_headings=exclude_headings,
    )
    sys_prompt, usr_prompt = build_planning_prompts(
        sanitized_app=sanitized_app,
        goal=goal,
        profiles=profiles,
    )
    approx_tokens = max(1, (len(sys_prompt) + len(usr_prompt)) // 4)
    budget_preview = evaluate_preflight_budget(
        provider=provider,
        model_id=cap.model_id,
        estimated_input_tokens=approx_tokens,
        max_output_tokens=capped_output,
        enforce=False,
    )
    return PlanningPreview(
        provider=provider,
        model_id=cap.model_id,
        outbound_host=PROVIDER_OUTBOUND_HOSTS[provider],
        privacy_notice=get_provider_privacy_notice(provider),
        excluded_summary=EXCLUDED_DATA_SUMMARY,
        estimated_input_tokens=approx_tokens,
        max_output_tokens=capped_output,
        estimated_cost_label=budget_preview.display_cost,
        payload_sha256=payload_sha256,
        prompt_template_version=PLAN_PROMPT_VERSION,
        sanitized_app=sanitized_app,
        system_prompt=sys_prompt,
        user_prompt=usr_prompt,
    )


async def generate_candidate_plan(
    *,
    workspace_dir: Path,
    preview: PlanningPreview,
    goal: str,
    profiles: list[BehaviorProfileId],
    consent_granted: bool,
    max_actions_per_scenario: int = 30,
    max_input_tokens_limit: int = 32_000,
    max_output_tokens_limit: int = 4_096,
    max_estimated_usd: float = 0.50,
    require_known_price: bool = False,
    timeout_seconds: float = 60.0,
    scope: TargetScope | None = None,
    adapter: LLMProvider | None = None,
    allow_one_shot_key: bool = False,
) -> tuple[CandidatePlan, LLMUsageRecord]:
    """Execute one bounded AI planning call after explicit consent and persist draft plan."""
    if not consent_granted:
        raise ConsentRequiredError(
            "Outbound AI planning requires explicit user consent.",
            hint="Re-run interactively to confirm or pass --consent-send-data in CI.",
        )

    evaluate_preflight_budget(
        provider=preview.provider,
        model_id=preview.model_id,
        estimated_input_tokens=preview.estimated_input_tokens,
        max_output_tokens=preview.max_output_tokens,
        max_input_tokens_limit=max_input_tokens_limit,
        max_output_tokens_limit=max_output_tokens_limit,
        max_estimated_usd_per_plan=max_estimated_usd,
        require_known_price=require_known_price,
        enforce=True,
    )

    cred = resolve_credential(preview.provider, allow_one_shot=allow_one_shot_key)
    schema = build_provider_json_schema(ProposedScenarioResponse, provider=preview.provider)
    request = ProviderRequest(
        provider=preview.provider,
        model_id=preview.model_id,
        system_prompt=preview.system_prompt,
        user_prompt=preview.user_prompt,
        json_schema=schema,
        max_output_tokens=preview.max_output_tokens,
        timeout_seconds=timeout_seconds,
    )

    active_adapter = adapter or get_provider_adapter(preview.provider)
    plan_id = f"plan_{uuid.uuid4().hex[:12]}"
    run_repo = RunRepository(workspace_dir)

    response, usage_record = await invoke_and_record_usage(
        active_adapter,
        request,
        api_key=cred.get_secret_value(),
        payload_sha256=preview.payload_sha256,
        prompt_template_version=preview.prompt_template_version,
        repository=run_repo,
        plan_id=plan_id,
    )

    if response.refusal_message is not None:
        raise ProviderError(
            f"Provider refused planning request: {response.refusal_message}",
            code="provider_refusal",
        )
    if response.truncated or response.parsed_payload is None:
        raise ProviderError(
            "Provider returned an incomplete or unparseable structured response.",
            code="invalid_structured_output",
        )

    proposed = ProposedScenarioResponse.model_validate(response.parsed_payload)
    plan_repo = PlanRepository(workspace_dir)
    existing_ids = (
        {p.stem for p in plan_repo.scenarios_dir.glob("*.json")}
        if plan_repo.scenarios_dir.is_dir()
        else set()
    )

    plan = transform_and_validate_plan(
        proposed=proposed,
        plan_id=plan_id,
        provider=preview.provider,
        model_id=preview.model_id,
        prompt_template_version=preview.prompt_template_version,
        app_model_sha256=preview.payload_sha256,
        sanitized_app=preview.sanitized_app,
        goal=goal,
        profiles=profiles,
        usage_request_ids=[usage_record.request_id],
        max_actions_per_scenario=max_actions_per_scenario,
        scope=scope,
        existing_scenario_ids=existing_ids,
    )
    plan_repo.save_plan(plan)
    return plan, usage_record
