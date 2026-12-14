"""Shared offline tests for all provider adapters and structured-output schemas."""

from __future__ import annotations

from typing import Any

import pytest

from tracewise.core.ai import ProposedScenarioResponse, ProviderId
from tracewise.llm.adapters import build_provider_json_schema, get_provider_adapter
from tracewise.llm.protocol import LLMProvider
from tracewise.llm.registry import SUPPORTED_PROVIDERS


def _walk_dicts(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        found.append(node)
        for v in node.values():
            found.extend(_walk_dicts(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(_walk_dicts(item))
    return found


@pytest.mark.unit
@pytest.mark.parametrize("provider", SUPPORTED_PROVIDERS)
def test_provider_adapter_factory_and_schema_compatibility(provider: ProviderId) -> None:
    adapter = get_provider_adapter(provider)
    assert isinstance(adapter, LLMProvider)
    assert adapter.provider_id == provider

    schema = build_provider_json_schema(ProposedScenarioResponse, provider=provider)
    assert "$defs" not in schema

    for obj in _walk_dicts(schema):
        assert "oneOf" not in obj
        assert "discriminator" not in obj
        assert "$ref" not in obj
        if provider in {"anthropic", "gemini"}:
            for unsupported in ("pattern", "minLength", "maxLength", "format", "uniqueItems"):
                assert unsupported not in obj
        if obj.get("type") == "object" and "properties" in obj:
            assert obj.get("additionalProperties") is False
            assert set(obj.get("required", [])) == set(obj["properties"].keys())
