"""Unit tests for Scenario schema, all 11 allowlisted actions, and YAML/JSON parsing."""

import json

import pytest

from tracewise.core.errors import ValidationError
from tracewise.core.scenario import Scenario
from tracewise.scenarios.validator import parse_scenario_text, validate_scenario


@pytest.mark.unit
def test_all_eleven_actions_validate_from_json_and_yaml() -> None:
    payload = {
        "schema_version": 1,
        "id": "SC-ALL-11",
        "name": "Exercise all 11 actions",
        "risk": "medium",
        "steps": [
            {"action": "navigate", "target": "/feedback"},
            {"action": "wait_for", "target": {"role": "heading", "name": "Feedback"}},
            {"action": "fill", "target": {"label": "Email"}, "value": "dev@example.test"},
            {"action": "select", "target": {"label": "Topic"}, "value": "bug"},
            {"action": "check", "target": {"label": "Subscribe"}},
            {"action": "uncheck", "target": {"label": "Subscribe"}},
            {"action": "click", "target": {"role": "button", "name": "Send feedback"}},
            {"action": "assert_visible", "target": {"test_id": "feedback-success"}},
            {
                "action": "assert_text",
                "target": {"test_id": "feedback-success"},
                "expected": "Thank you",
            },
            {"action": "assert_url", "expected": "/feedback", "match": "contains"},
            {"action": "screenshot", "name": "feedback_result"},
        ],
    }

    from_json = parse_scenario_text(json.dumps(payload), suffix=".json")
    assert isinstance(from_json, Scenario)
    assert from_json.requires_approval is True
    assert len(from_json.steps) == 11

    yaml_text = """
schema_version: 1
id: SC-YAML-1
name: YAML smoke
steps:
  - action: navigate
    target: /
  - action: assert_visible
    target:
      role: heading
      name: Tracewise Demo Store
"""
    from_yaml = parse_scenario_text(yaml_text, suffix=".yaml")
    assert from_yaml.id == "SC-YAML-1"
    assert from_yaml.requires_approval is False


@pytest.mark.unit
def test_max_actions_limit_enforced() -> None:
    payload = {
        "schema_version": 1,
        "id": "SC-LIMIT",
        "name": "Limit test",
        "steps": [
            {"action": "navigate", "target": "/"},
            {"action": "screenshot", "name": "step_2"},
            {"action": "screenshot", "name": "step_3"},
        ],
    }
    scenario = parse_scenario_text(json.dumps(payload))
    with pytest.raises(ValidationError, match="exceeding max_actions_per_scenario"):
        validate_scenario(scenario, max_actions=2)
