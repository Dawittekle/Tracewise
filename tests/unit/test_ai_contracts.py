"""Unit tests for pure post-M8 AI contracts in `tracewise.core.ai`."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tracewise.core.ai import (
    CandidatePlan,
    LLMUsageRecord,
    PricingEntry,
    ProposedScenarioItem,
    ProposedScenarioResponse,
    ProviderCapability,
    RejectedProposal,
    SanitizedAppModel,
    SanitizedElement,
    SanitizedRoute,
)
from tracewise.core.scenario import AssertVisibleStep, LocatorSpec, NavigateStep, Scenario


@pytest.mark.unit
def test_sanitized_app_model_and_wire_response_forbid_extra_fields() -> None:
    model = SanitizedAppModel(
        project_name="demo",
        base_origin="http://127.0.0.1:8000",
        routes=[
            SanitizedRoute(
                path="/products",
                status_code=200,
                title="Products",
                headings=["Featured"],
                elements=[
                    SanitizedElement(
                        kind="link",
                        role="link",
                        name="View item",
                        href_path="/products/1",
                    )
                ],
            )
        ],
    )
    assert model.schema_version == 1

    with pytest.raises(ValidationError):
        SanitizedAppModel.model_validate({**model.model_dump(), "cookies": ["session=abc"]})

    wire = ProposedScenarioResponse(
        assumptions=["Guest user starts unauthenticated"],
        coverage_notes=["Covers catalog browsing"],
        scenarios=[
            ProposedScenarioItem(
                id="AI-SC-001",
                name="Browse products",
                goal="Inspect product page",
                profile="first_time_user",
                rationale="Exercises primary navigation",
                steps=[
                    NavigateStep(action="navigate", target="/products"),
                    AssertVisibleStep(
                        action="assert_visible",
                        target=LocatorSpec(role="heading", name="Featured"),
                    ),
                ],
            )
        ],
    )
    assert len(wire.scenarios) == 1

    with pytest.raises(ValidationError):
        ProposedScenarioItem.model_validate(
            {**wire.scenarios[0].model_dump(), "requires_approval": False}
        )


@pytest.mark.unit
def test_candidate_plan_usage_record_and_pricing_invariants() -> None:
    sc = Scenario(
        id="AI-SC-001",
        name="Browse products",
        goal="Inspect product page",
        risk="low",
        steps=[NavigateStep(action="navigate", target="/products")],
        metadata={"source": "ai_draft"},
    )
    plan = CandidatePlan(
        plan_id="plan-20261214T000000Z-abc123",
        provider="openai",
        model_id="gpt-test-1",
        prompt_template_version="2026-12-v1",
        app_model_sha256="a" * 64,
        base_origin="http://127.0.0.1:8000",
        goal="Smoke browse",
        profiles=["first_time_user"],
        scenarios=[sc],
        rejected_scenarios=[
            RejectedProposal(
                scenario_id="AI-BAD",
                name="Blocked",
                reason="Off-origin navigate",
                code="target_policy_error",
            )
        ],
        usage_request_ids=["req-1"],
    )
    reloaded = CandidatePlan.model_validate_json(plan.model_dump_json())
    assert reloaded.plan_schema_version == 1
    assert len(reloaded.scenarios) == 1
    assert len(reloaded.rejected_scenarios) == 1

    unavailable = LLMUsageRecord(
        request_id="req-1",
        plan_id=plan.plan_id,
        provider="openai",
        model_id="unknown-model",
        duration_ms=120,
        status="ok",
        attempt_count=1,
        input_tokens=500,
        output_tokens=200,
        estimated_cost_usd=None,
        cost_status="unavailable",
        prompt_template_version="2026-12-v1",
        payload_sha256="b" * 64,
    )
    assert unavailable.estimated_cost_usd is None

    with pytest.raises(ValidationError):
        LLMUsageRecord(
            request_id="req-bad",
            provider="openai",
            model_id="unknown-model",
            duration_ms=10,
            status="ok",
            attempt_count=1,
            estimated_cost_usd="0.00",
            cost_status="unavailable",
            prompt_template_version="2026-12-v1",
            payload_sha256="b" * 64,
        )

    pricing = PricingEntry(
        provider="anthropic",
        model_id="claude-sonnet-test",
        effective_date="2026-12-01",
        reviewed_at="2026-12-14",
        source_url="https://platform.claude.com/docs/en/about-claude/pricing",
        input_per_mtok_usd="3.00",
        output_per_mtok_usd="15.00",
        cache_read_per_mtok_usd="0.30",
        cache_write_per_mtok_usd="3.75",
    )
    assert pricing.input_per_mtok_usd == "3.00"

    cap = ProviderCapability(
        provider="gemini",
        model_id="gemini-test",
        supports_structured_outputs=True,
        supports_reasoning_tokens=True,
        max_input_tokens=128_000,
        max_output_tokens=8_192,
    )
    assert cap.supports_structured_outputs
