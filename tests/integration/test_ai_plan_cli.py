"""Integration tests for `tracewise ai plan` (--preview, consent gate) and `plans` CLI."""

from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from tracewise.cli.app import app
from tracewise.core.ai import ProposedScenarioItem, ProposedScenarioResponse
from tracewise.core.application_model import ApplicationModel, DiscoveryStats, RouteRecord
from tracewise.core.errors import ConsentRequiredError
from tracewise.core.scenario import FillStep, LocatorSpec, NavigateStep
from tracewise.llm.protocol import ProviderResponse
from tracewise.planning import planner as planner_mod
from tracewise.storage.repository import RunRepository

runner = CliRunner()


def _seed_scan(ws_dir: Path) -> None:
    app_model = ApplicationModel(
        base_url="http://127.0.0.1:8000/",
        base_origin="http://127.0.0.1:8000",
        routes=[RouteRecord(path="/", url="http://127.0.0.1:8000/", depth=0, title="Home")],
        stats=DiscoveryStats(
            routes_visited=1,
            routes_skipped=0,
            navigations_attempted=1,
            max_depth_reached=0,
            duration_ms=10,
        ),
    )
    RunRepository(ws_dir).save_application_model(app_model)


@pytest.mark.integration
def test_ai_plan_preview_makes_zero_network_calls_and_requires_consent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws_dir = tmp_path / ".tracewise"
    _seed_scan(ws_dir)

    def _forbid_socket(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Network socket call attempted during --preview!")

    monkeypatch.setattr(socket, "create_connection", _forbid_socket)

    prev = runner.invoke(
        app,
        ["ai", "plan", "--workspace", str(ws_dir), "--provider", "openai", "--preview", "--json"],
    )
    assert prev.exit_code == 0, prev.stdout
    data = json.loads(prev.stdout)
    assert data["mode"] == "preview"
    assert data["provider"] == "openai"
    assert data["outbound_host"] == "https://api.openai.com"

    # Non-interactive without --consent-send-data must fail closed with ConsentRequiredError.
    no_consent = runner.invoke(
        app,
        ["ai", "plan", "--workspace", str(ws_dir), "--provider", "openai"],
    )
    assert no_consent.exit_code != 0
    assert isinstance(no_consent.exception, ConsentRequiredError)
    assert no_consent.exception.exit_code == 2


@pytest.mark.integration
def test_ai_plan_generate_list_show_and_accept_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws_dir = tmp_path / ".tracewise"
    _seed_scan(ws_dir)

    fake_key = "sk-" + "fake-key-" + "1234567890"
    monkeypatch.setenv("OPENAI_API_KEY", fake_key)
    proposed = ProposedScenarioResponse(
        assumptions=["Local app running."],
        coverage_notes=[],
        scenarios=[
            ProposedScenarioItem(
                id="ai-login-check",
                name="AI Login Check",
                goal="Fill login field.",
                profile="task_focused_user",
                rationale="Draft test.",
                steps=[
                    NavigateStep(action="navigate", target="/"),
                    FillStep(
                        action="fill",
                        target=LocatorSpec(css="[name='email']"),
                        value="user@example.invalid",
                    ),
                ],
            )
        ],
    )

    class _FakeAdapter:
        provider_id = "openai"

        async def generate_structured_plan(self, request: Any, *, api_key: str) -> ProviderResponse:
            assert api_key == fake_key
            return ProviderResponse(
                provider="openai",
                model_id=request.model_id,
                raw_text=proposed.model_dump_json(),
                parsed_payload=proposed.model_dump(mode="json"),
                provider_request_id="resp_cli_1",
                input_tokens=150,
                output_tokens=60,
                provider_total_tokens=210,
            )

    monkeypatch.setattr(planner_mod, "get_provider_adapter", lambda _pid: _FakeAdapter())

    gen = runner.invoke(
        app,
        [
            "ai",
            "plan",
            "--workspace",
            str(ws_dir),
            "--provider",
            "openai",
            "--consent-send-data",
            "--json",
        ],
    )
    assert gen.exit_code == 0, gen.stdout
    gen_data = json.loads(gen.stdout)
    plan_id = gen_data["plan"]["plan_id"]
    assert gen_data["usage"]["status"] == "ok"

    listed = runner.invoke(app, ["ai", "plans", "list", "--workspace", str(ws_dir), "--json"])
    assert listed.exit_code == 0, listed.stdout
    assert json.loads(listed.stdout)[0]["plan_id"] == plan_id

    shown = runner.invoke(
        app, ["ai", "plans", "show", plan_id, "--workspace", str(ws_dir), "--json"]
    )
    assert shown.exit_code == 0, shown.stdout
    assert json.loads(shown.stdout)["scenarios"][0]["id"] == "ai-login-check"

    accepted = runner.invoke(
        app, ["ai", "plans", "accept", plan_id, "--workspace", str(ws_dir), "--json"]
    )
    assert accepted.exit_code == 0, accepted.stdout
    scenario_file = ws_dir / "scenarios" / "ai-login-check.json"
    assert scenario_file.is_file()

    # Accepted mutating scenario still requires --approve-risky under `tracewise test`!
    test_res = runner.invoke(
        app,
        [
            "test",
            "--workspace",
            str(ws_dir),
            "--scenario",
            str(scenario_file),
            "--target",
            "http://127.0.0.1:8000",
        ],
    )
    assert test_res.exit_code != 0
