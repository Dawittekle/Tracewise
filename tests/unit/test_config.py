"""Unit tests for configuration schema, precedence, and secret-free rules."""

from pathlib import Path

import pytest

from tracewise.config.loader import dump_config_yaml, load_config
from tracewise.config.models import TracewiseConfig
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import ConfigError


@pytest.mark.unit
def test_default_config_bounds() -> None:
    cfg = TracewiseConfig()
    assert cfg.version == 1
    assert cfg.execution.workers == 1
    assert cfg.execution.max_scenarios == 10
    assert cfg.execution.max_actions_per_scenario == 30
    assert cfg.execution.action_timeout_ms == 15_000
    assert cfg.execution.scenario_timeout_seconds == 180


@pytest.mark.unit
def test_precedence_cli_over_env_over_yaml_over_defaults(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    ws.mkdir()
    (ws / "config.yaml").write_text(
        "version: 1\nexecution:\n  workers: 2\n  max_scenarios: 12\n",
        encoding="utf-8",
    )

    cfg = load_config(
        workspace=ws,
        environ={
            "TRACEWISE_EXECUTION_WORKERS": "4",
            "TRACEWISE_EXECUTION_MAX_SCENARIOS": "15",
        },
        cli_overrides={"execution": {"workers": 6}},
    )
    assert cfg.execution.workers == 6
    assert cfg.execution.max_scenarios == 15


@pytest.mark.unit
@pytest.mark.parametrize(
    "yaml_body",
    [
        "version: 1\nunknown_section: {}\n",
        "version: 2\n",
        "version: 1\nexecution:\n  workers: 9\n",
        "version: 1\nexecution:\n  max_scenarios: 21\n",
        "version: 1\nexecution:\n  max_actions_per_scenario: 51\n",
        "version: 1\nexecution:\n  action_timeout_ms: 60001\n",
        "version: 1\nexecution:\n  scenario_timeout_seconds: 601\n",
        "version: 1\ntarget:\n  base_url: file:///etc/passwd\n",
        "version: 1\ntarget:\n  base_url: http://user:pass@localhost:3000\n",
        "version: 1\nproject:\n  api_key: supersecret\n",
        "version: 1\nllm:\n  provider: openai\n",
    ],
)
def test_invalid_or_unsafe_config_rejected(tmp_path: Path, yaml_body: str) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml_body, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(config_path=cfg_path)


@pytest.mark.unit
def test_dump_and_reload_round_trip(tmp_path: Path) -> None:
    original = TracewiseConfig()
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(dump_config_yaml(original), encoding="utf-8")
    reloaded = load_config(config_path=cfg_path)
    assert reloaded == original


@pytest.mark.unit
def test_workspace_resolution_env_and_explicit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_ws = tmp_path / "env-ws"
    monkeypatch.setenv("TRACEWISE_WORKSPACE", str(env_ws))
    assert resolve_workspace_dir() == env_ws.resolve()

    explicit_ws = tmp_path / "explicit-ws"
    assert resolve_workspace_dir(explicit_ws) == explicit_ws.resolve()
