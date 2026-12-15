"""Unit tests for deterministic plan validation, risk engine, and PlanRepository."""

from __future__ import annotations

from pathlib import Path

import pytest

from tracewise.core.ai import (
    ProposedScenarioItem,
    ProposedScenarioResponse,
    SanitizedAppModel,
    SanitizedRoute,
)
from tracewise.core.scenario import (
    ClickStep,
    FillStep,
    LocatorSpec,
    NavigateStep,
    Scenario,
)
from tracewise.planning.repository import PlanRepository
from tracewise.planning.validator import transform_and_validate_plan


def _sanitized_app() -> SanitizedAppModel:
    return SanitizedAppModel(
        project_name="Test App",
        base_origin="http://127.0.0.1:8000",
        routes=[SanitizedRoute(path="/", title="Home"), SanitizedRoute(path="/form", title="Form")],
    )


@pytest.mark.unit
def test_transform_and_validate_plan_risk_quarantine_and_accept(tmp_path: Path) -> None:
    proposed = ProposedScenarioResponse(
        assumptions=["Local server is up."],
        coverage_notes=[],
        scenarios=[
            ProposedScenarioItem(
                id="read-home",
                name="Read Home",
                goal="Visit home.",
                profile="first_time_user",
                rationale="Smoke check.",
                steps=[NavigateStep(action="navigate", target="/")],
            ),
            ProposedScenarioItem(
                id="submit-form",
                name="Submit Form",
                goal="Fill form.",
                profile="task_focused_user",
                rationale="Mutating form test.",
                steps=[
                    NavigateStep(action="navigate", target="/form"),
                    FillStep(
                        action="fill",
                        target=LocatorSpec(label="Email"),
                        value="test@example.invalid",
                    ),
                ],
            ),
            ProposedScenarioItem(
                id="delete-account",
                name="Delete Account",
                goal="Delete record.",
                profile="edge_case_user",
                rationale="Destructive test.",
                steps=[
                    NavigateStep(action="navigate", target="/form"),
                    ClickStep(
                        action="click",
                        target=LocatorSpec(role="button", name="Delete"),
                    ),
                ],
            ),
            ProposedScenarioItem(
                id="read-home",
                name="Duplicate Read Home",
                goal="Duplicate.",
                profile="returning_user",
                rationale="Duplicate id.",
                steps=[NavigateStep(action="navigate", target="/")],
            ),
            ProposedScenarioItem(
                id="ssrf-attempt",
                name="SSRF Attempt",
                goal="Bad origin.",
                profile="edge_case_user",
                rationale="Should be quarantined.",
                steps=[NavigateStep(action="navigate", target="https://evil.example.com/steal")],
            ),
        ],
    )

    plan = transform_and_validate_plan(
        proposed=proposed,
        plan_id="plan_test_1",
        provider="openai",
        model_id="gpt-5.4-mini",
        prompt_template_version="2026-12-v1",
        app_model_sha256="a" * 64,
        sanitized_app=_sanitized_app(),
        goal="Smoke & form validation",
        profiles=["first_time_user", "task_focused_user"],
        usage_request_ids=["llm_001"],
    )

    by_id = {sc.id: sc for sc in plan.scenarios}
    assert set(by_id.keys()) == {"read-home", "submit-form", "delete-account"}
    assert by_id["read-home"].risk == "low"
    assert by_id["read-home"].requires_approval is False
    assert by_id["submit-form"].risk == "medium"
    assert by_id["submit-form"].requires_approval is True
    assert by_id["delete-account"].risk == "high"
    assert by_id["delete-account"].requires_approval is True

    rej_codes = {r.scenario_id: r.code for r in plan.rejected_scenarios}
    assert rej_codes["read-home"] == "duplicate_id"
    assert rej_codes["ssrf-attempt"] == "safety_rejected"

    repo = PlanRepository(tmp_path / ".tracewise")
    repo.save_plan(plan)
    loaded = repo.load_plan("plan_test_1")
    assert loaded.plan_id == "plan_test_1"
    assert len(repo.list_plans()) == 1

    written = repo.accept_plan("plan_test_1", scenario_ids=["submit-form"])
    assert len(written) == 1
    promoted = Scenario.model_validate_json(written[0].read_text(encoding="utf-8"))
    assert promoted.risk == "medium"
    assert promoted.requires_approval is True
