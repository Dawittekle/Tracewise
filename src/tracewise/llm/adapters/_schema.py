"""Provider-compatible JSON Schema normalization for structured outputs."""

from __future__ import annotations

import copy
from typing import Any

from pydantic import BaseModel

from tracewise.core.ai import ProviderId


def _inline_refs(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_inline_refs(item, defs) for item in node]
    if not isinstance(node, dict):
        return node

    if "$ref" in node:
        ref = str(node["$ref"])
        prefix = "#/$defs/"
        if ref.startswith(prefix):
            def_name = ref[len(prefix) :]
            target = copy.deepcopy(defs[def_name])
            merged = {k: v for k, v in node.items() if k != "$ref"}
            if merged:
                target.update(merged)
            return _inline_refs(target, defs)

    return {k: _inline_refs(v, defs) for k, v in node.items() if k != "$defs"}


def _normalize_schema_node(node: Any, *, provider: ProviderId) -> Any:
    if isinstance(node, list):
        return [_normalize_schema_node(item, provider=provider) for item in node]
    if not isinstance(node, dict):
        return node

    out: dict[str, Any] = {}
    for key, value in node.items():
        if key == "discriminator":
            continue
        if key == "oneOf":
            out["anyOf"] = _normalize_schema_node(value, provider=provider)
            continue
        if provider in {"anthropic", "gemini"} and key in {
            "pattern",
            "minLength",
            "maxLength",
            "format",
            "uniqueItems",
        }:
            continue
        out[key] = _normalize_schema_node(value, provider=provider)

    if out.get("type") == "object" or "properties" in out:
        props = out.get("properties")
        if isinstance(props, dict):
            out["type"] = "object"
            out["additionalProperties"] = False
            out["required"] = list(props.keys())
        elif "additionalProperties" not in out:
            out["additionalProperties"] = False

    return out


def build_provider_json_schema(
    model_cls: type[BaseModel],
    *,
    provider: ProviderId,
) -> dict[str, Any]:
    """Build a strict, inlined JSON Schema compatible with `provider`."""
    raw = model_cls.model_json_schema()
    defs = raw.get("$defs", {})
    inlined = _inline_refs(raw, defs if isinstance(defs, dict) else {})
    normalized = _normalize_schema_node(inlined, provider=provider)
    if not isinstance(normalized, dict):
        raise TypeError("Expected normalized JSON schema to be a dict.")
    return normalized
