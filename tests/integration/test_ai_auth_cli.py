"""Integration tests for `tracewise ai auth` and `tracewise ai providers` CLI."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from tracewise.cli import ai_cmd
from tracewise.cli.app import app

runner = CliRunner()


@pytest.mark.integration
def test_ai_providers_json_and_auth_status_without_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    res = runner.invoke(app, ["ai", "providers", "--json"])
    assert res.exit_code == 0, res.stdout
    data = json.loads(res.stdout)
    provider_names = [p["provider"] for p in data["providers"]]
    assert provider_names == ["openai", "anthropic", "gemini"]
    assert len(data["models"]) >= 9

    fake_secret = "sk-" + "supersecret-value-" + "1234567890"
    monkeypatch.setenv("OPENAI_API_KEY", fake_secret)
    status_res = runner.invoke(app, ["ai", "auth", "status", "--provider", "openai", "--json"])
    assert status_res.exit_code == 0, status_res.stdout
    assert fake_secret not in status_res.stdout
    assert "supersecret" not in status_res.stdout
    status_data = json.loads(status_res.stdout)
    assert status_data[0]["provider"] == "openai"
    assert status_data[0]["configured"] is True
    assert status_data[0]["source"] == "env"


@pytest.mark.integration
def test_ai_auth_add_uses_hidden_prompt_and_never_accepts_api_key_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_flag = runner.invoke(app, ["ai", "auth", "add", "openai", "--api-key", "sk-bad"])
    assert bad_flag.exit_code == 2

    stored: list[tuple[str, str]] = []
    hidden_val = "sk-" + "hidden-" + "9876543210"
    monkeypatch.setattr(ai_cmd, "_read_hidden_api_key", lambda _pid: hidden_val)
    monkeypatch.setattr(
        ai_cmd,
        "store_credential",
        lambda pid, secret: stored.append((pid, secret)) or "keyring.backends.macOS.Keyring",
    )

    res = runner.invoke(app, ["ai", "auth", "add", "openai"])
    assert res.exit_code == 0, res.stdout
    assert stored == [("openai", hidden_val)]
    assert hidden_val not in res.stdout
