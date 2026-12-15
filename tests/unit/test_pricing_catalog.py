"""Unit tests for versioned pricing catalog and fixed-point Decimal cost calculation."""

from __future__ import annotations

import pytest

from tracewise.llm.pricing import calculate_estimated_cost, load_pricing_catalog, lookup_pricing
from tracewise.llm.registry import list_provider_capabilities


@pytest.mark.unit
def test_pricing_catalog_covers_all_curated_models() -> None:
    catalog = load_pricing_catalog()
    assert catalog.catalog_version == "2026-12-14"
    for cap in list_provider_capabilities():
        entry, ver = lookup_pricing(cap.provider, cap.model_id, catalog=catalog)
        assert ver == catalog.catalog_version
        assert entry is not None, f"Missing pricing entry for {cap.provider}/{cap.model_id}"


@pytest.mark.unit
def test_calculate_estimated_cost_handles_known_partial_and_unknown_models() -> None:
    # OpenAI: 1,000,000 total input (400k cached + 600k uncached) + 500k output on gpt-5.4-mini
    # (0.6 * 0.40) + (0.4 * 0.10) + (0.5 * 1.60) = 0.24 + 0.04 + 0.80 = 1.080000
    oa = calculate_estimated_cost(
        provider="openai",
        model_id="gpt-5.4-mini",
        input_tokens=1_000_000,
        cached_input_tokens=400_000,
        output_tokens=500_000,
    )
    assert oa.cost_status == "estimated"
    assert oa.estimated_cost_usd == "1.080000"
    assert oa.pricing_catalog_version == "2026-12-14"

    # Anthropic: 500k uncached + 1M cache_read + 200k cache_write + 100k output on claude-sonnet-4-6
    # (0.5 * 3.00) + (1.0 * 0.30) + (0.2 * 3.75) + (0.1 * 15.00) = 1.5 + 0.3 + 0.75 + 1.5 = 4.050000
    anth = calculate_estimated_cost(
        provider="anthropic",
        model_id="claude-sonnet-4-6",
        input_tokens=500_000,
        cached_input_tokens=1_000_000,
        cache_write_tokens=200_000,
        output_tokens=100_000,
    )
    assert anth.cost_status == "estimated"
    assert anth.estimated_cost_usd == "4.050000"

    # Gemini: thoughts_token_count billed at output rate
    # 1M input (0 cached) * 0.30 + (500k + 500k) * 2.50 = 0.30 + 2.50 = 2.800000
    gem = calculate_estimated_cost(
        provider="gemini",
        model_id="gemini-2.5-flash",
        input_tokens=1_000_000,
        output_tokens=500_000,
        reasoning_tokens=500_000,
    )
    assert gem.cost_status == "estimated"
    assert gem.estimated_cost_usd == "2.800000"

    # Unknown model -> unavailable (None, never $0.00)
    unk = calculate_estimated_cost(
        provider="openai",
        model_id="unlisted-custom-model",
        input_tokens=1000,
        output_tokens=500,
    )
    assert unk.cost_status == "unavailable"
    assert unk.estimated_cost_usd is None
    assert unk.pricing_catalog_version is None

    # Partial token availability
    part = calculate_estimated_cost(
        provider="openai",
        model_id="gpt-5.4-mini",
        input_tokens=1000,
        output_tokens=None,
    )
    assert part.cost_status == "partial"
    assert part.estimated_cost_usd is not None
