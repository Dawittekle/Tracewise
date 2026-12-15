"""Versioned USD pricing catalog loader and fixed-point Decimal cost estimator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from tracewise.core.ai import CostStatus, PricingEntry, ProviderId

_ONE_MILLION = Decimal("1000000")
_USD_QUANT = Decimal("0.000001")
_CATALOG_PATH = Path(__file__).with_name("pricing_catalog.json")


class PricingCatalog(BaseModel):
    """Versioned pricing catalog parsed from pricing_catalog.json."""

    model_config = ConfigDict(extra="forbid")

    catalog_version: str = Field(min_length=1, max_length=64)
    entries: list[PricingEntry] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CostCalculation:
    """Result of local USD cost estimation (never fabricated as $0.00 when unknown)."""

    estimated_cost_usd: str | None
    cost_status: CostStatus
    pricing_catalog_version: str | None
    pricing_effective_date: str | None


@lru_cache(maxsize=1)
def load_pricing_catalog(catalog_path: Path = _CATALOG_PATH) -> PricingCatalog:
    """Load and validate the bundled pricing catalog JSON."""
    raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    return PricingCatalog.model_validate(raw)


def lookup_pricing(
    provider: ProviderId,
    model_id: str,
    *,
    catalog: PricingCatalog | None = None,
) -> tuple[PricingEntry | None, str]:
    """Return `(PricingEntry | None, catalog_version)` for `(provider, model_id)`."""
    cat = catalog or load_pricing_catalog()
    for entry in cat.entries:
        if entry.provider == provider and entry.model_id == model_id:
            return entry, cat.catalog_version
    return None, cat.catalog_version


def _format_usd(amount: Decimal) -> str:
    return f"{amount.quantize(_USD_QUANT, rounding=ROUND_HALF_UP):.6f}"


def calculate_estimated_cost(
    *,
    provider: ProviderId,
    model_id: str,
    input_tokens: int | None,
    output_tokens: int | None,
    cached_input_tokens: int | None = None,
    cache_write_tokens: int | None = None,
    reasoning_tokens: int | None = None,
    catalog: PricingCatalog | None = None,
) -> CostCalculation:
    """Compute fixed-point USD estimate, returning `unavailable` when price/tokens are absent."""
    entry, catalog_version = lookup_pricing(provider, model_id, catalog=catalog)
    if entry is None:
        return CostCalculation(
            estimated_cost_usd=None,
            cost_status="unavailable",
            pricing_catalog_version=None,
            pricing_effective_date=None,
        )

    if input_tokens is None and output_tokens is None:
        return CostCalculation(
            estimated_cost_usd=None,
            cost_status="unavailable",
            pricing_catalog_version=catalog_version,
            pricing_effective_date=entry.effective_date,
        )

    partial = input_tokens is None or output_tokens is None
    total = Decimal("0")

    if input_tokens is not None:
        if provider == "anthropic":
            uncached_in = input_tokens
        else:
            uncached_in = max(0, input_tokens - (cached_input_tokens or 0))
        total += (Decimal(uncached_in) / _ONE_MILLION) * Decimal(entry.input_per_mtok_usd)

    if cached_input_tokens:
        if entry.cache_read_per_mtok_usd is not None:
            total += (Decimal(cached_input_tokens) / _ONE_MILLION) * Decimal(
                entry.cache_read_per_mtok_usd
            )
        else:
            partial = True

    if cache_write_tokens:
        if entry.cache_write_per_mtok_usd is not None:
            total += (Decimal(cache_write_tokens) / _ONE_MILLION) * Decimal(
                entry.cache_write_per_mtok_usd
            )
        else:
            partial = True

    if output_tokens is not None:
        billable_out = output_tokens
        if provider == "gemini" and reasoning_tokens:
            billable_out += reasoning_tokens
        total += (Decimal(billable_out) / _ONE_MILLION) * Decimal(entry.output_per_mtok_usd)

    status: CostStatus = "partial" if partial else "estimated"
    return CostCalculation(
        estimated_cost_usd=_format_usd(total),
        cost_status=status,
        pricing_catalog_version=catalog_version,
        pricing_effective_date=entry.effective_date,
    )
