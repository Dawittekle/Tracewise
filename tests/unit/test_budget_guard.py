"""Unit tests for pre-flight budget circuit breakers and historical cost snapshots."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tracewise.core.ai import ProposedScenarioItem, ProposedScenarioResponse
from tracewise.core.errors import BudgetError
from tracewise.core.scenario import NavigateStep
from tracewise.llm.adapters import OpenAIAdapter, build_provider_json_schema
from tracewise.llm.budget import evaluate_preflight_budget
from tracewise.llm.protocol import ProviderRequest
from tracewise.llm.usage import invoke_and_record_usage
from tracewise.storage.repository import RunRepository


@pytest.mark.unit
def test_evaluate_preflight_budget_enforces_token_usd_and_known_price_limits() -> None:
    ok = evaluate_preflight_budget(
        provider="openai",
        model_id="gpt-5.4-mini",
        estimated_input_tokens=2000,
        max_output_tokens=4096,
        max_estimated_usd_per_plan=0.50,
    )
    assert ok.conservative_usd is not None
    assert ok.display_cost.startswith("~$")

    with pytest.raises(BudgetError) as in_exc:
        evaluate_preflight_budget(
            provider="openai",
            model_id="gpt-5.4-mini",
            estimated_input_tokens=50_000,
            max_output_tokens=4096,
            max_input_tokens_limit=32_000,
        )
    assert in_exc.value.code == "input_token_budget_exceeded"

    with pytest.raises(BudgetError) as usd_exc:
        evaluate_preflight_budget(
            provider="anthropic",
            model_id="claude-opus-4-6",
            estimated_input_tokens=30_000,
            max_output_tokens=16_000,
            max_output_tokens_limit=16_384,
            max_estimated_usd_per_plan=0.50,
        )
    assert usd_exc.value.code == "budget_exceeded"

    with pytest.raises(BudgetError) as price_exc:
        evaluate_preflight_budget(
            provider="openai",
            model_id="unlisted-model",
            estimated_input_tokens=1000,
            max_output_tokens=1000,
            require_known_price=True,
        )
    assert price_exc.value.code == "unknown_price"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_invoke_and_record_usage_snapshots_pricing_version_and_cost(tmp_path: Path) -> None:
    parsed = ProposedScenarioResponse(
        scenarios=[
            ProposedScenarioItem(
                id="smoke",
                name="Smoke",
                goal="Smoke",
                profile="first_time_user",
                rationale="Smoke",
                steps=[NavigateStep(action="navigate", target="http://127.0.0.1:8000/")],
            )
        ]
    )

    class _FakeResponses:
        async def parse(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(
                id="resp_cost_1",
                status="completed",
                output=[],
                output_text=parsed.model_dump_json(),
                output_parsed=parsed,
                usage=SimpleNamespace(
                    input_tokens=10_000,
                    output_tokens=2_000,
                    total_tokens=12_000,
                ),
            )

    adapter = OpenAIAdapter(
        client_factory=lambda **_kw: SimpleNamespace(responses=_FakeResponses())
    )
    repo = RunRepository(tmp_path / ".tracewise")
    req = ProviderRequest(
        provider="openai",
        model_id="gpt-5.4-mini",
        system_prompt="System",
        user_prompt="User",
        json_schema=build_provider_json_schema(ProposedScenarioResponse, provider="openai"),
    )

    _, rec = await invoke_and_record_usage(
        adapter,
        req,
        api_key="sk-test",
        payload_sha256="a" * 64,
        prompt_template_version="2026-12-v1",
        repository=repo,
    )
    assert rec.cost_status == "estimated"
    assert rec.estimated_cost_usd is not None
    assert rec.pricing_catalog_version == "2026-12-14"
    assert rec.pricing_effective_date == "2026-12-01"
