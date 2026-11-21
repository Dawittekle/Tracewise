"""Security and negative-input tests for Scenario validation."""

import ast
import json
from pathlib import Path

import pytest

from tracewise.core.errors import ValidationError
from tracewise.core.target_policy import TargetScope
from tracewise.scenarios.validator import parse_scenario_text, validate_scenario


@pytest.mark.security
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"schema_version": 99, "id": "SC-1", "name": "Bad ver", "steps": []},
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "Empty steps",
            "steps": [],
        },
        {
            "schema_version": 1,
            "id": "../escape",
            "name": "Bad ID",
            "steps": [{"action": "navigate", "target": "/"}],
        },
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "Unknown action",
            "steps": [{"action": "exec_shell", "command": "rm -rf /"}],
        },
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "JS eval",
            "steps": [{"action": "evaluate_js", "script": "alert(1)"}],
        },
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "Extra field",
            "steps": [{"action": "navigate", "target": "/", "script": "evil()"}],
        },
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "Empty locator",
            "steps": [{"action": "click", "target": {"name": "Submit"}}],
        },
        {
            "schema_version": 1,
            "id": "SC-1",
            "name": "Screenshot traversal",
            "steps": [{"action": "screenshot", "name": "../../etc/passwd"}],
        },
    ],
)
def test_malicious_or_malformed_scenarios_rejected(bad_payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        parse_scenario_text(json.dumps(bad_payload))


@pytest.mark.security
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_target",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "//evil.example.com/phish",
        "https://evil.example.com/login",
    ],
)
def test_unsafe_navigate_targets_rejected(bad_target: str) -> None:
    scope = TargetScope.from_base_url("http://127.0.0.1:8000")
    payload = {
        "schema_version": 1,
        "id": "SC-NAV",
        "name": "Bad nav",
        "steps": [{"action": "navigate", "target": bad_target}],
    }
    scenario = parse_scenario_text(json.dumps(payload))
    with pytest.raises(ValidationError):
        validate_scenario(scenario, scope=scope)


@pytest.mark.security
@pytest.mark.unit
def test_scenario_modules_do_not_import_playwright() -> None:
    for file_path in (
        Path("src/tracewise/core/scenario.py"),
        Path("src/tracewise/scenarios/validator.py"),
    ):
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        imports = {
            node.module.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        }
        assert "playwright" not in imports
