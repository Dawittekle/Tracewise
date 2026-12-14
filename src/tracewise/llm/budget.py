"""Pre-call conservative budget circuit breakers for AI planning."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from tracewise.core.ai import CostStatus, ProviderId
from tracewise.core.errors import BudgetError
from tracewise.llm.pricing import PricingCatalog, calculate_estimated_cost

ESTIMATE_DISCLAIMER = (
    "Estimated provider cost (USD); local calculation only, not a provider invoice."
)


@dataclass(frozen=True, slots=True)
class PreflightBudgetResult:
    """Pre-flight token and conservative USD budget check result."""

    estimated_input_tokens: int
    max_output_tokens: int
    conservative_usd: str | None
    cost_status: CostStatus
    pricing_catalog_version: str | None
    display_cost: str


def evaluate_preflight_budget(
    *,
    provider: ProviderId,
    model_id: str,
    estimated_input_tokens: int,
    max_output_tokens: int,
    max_input_tokens_limit: int = 32_000,
    max_output_tokens_limit: int = 4_096,
    max_estimated_usd_per_plan: float = 0.50,
    require_known_price: bool = False,
    enforce: bool = True,
    catalog: PricingCatalog | None = None,
) -> PreflightBudgetResult:
    """Estimate conservative worst-case USD cost and optionally enforce budget limits."""
    if enforce and estimated_input_tokens > max_input_tokens_limit:
        raise BudgetError(
            f"Estimated input tokens ({estimated_input_tokens}) exceed limit "
            f"({max_input_tokens_limit}).",
            code="input_token_budget_exceeded",
            hint="Use --exclude-route, --exclude-headings, or --max-routes to shrink the payload.",
        )

    if enforce and max_output_tokens > max_output_tokens_limit:
        raise BudgetError(
            f"Requested max_output_tokens ({max_output_tokens}) exceeds configured limit "
            f"({max_output_tokens_limit}).",
            code="output_token_budget_exceeded",
        )

    calc = calculate_estimated_cost(
        provider=provider,
        model_id=model_id,
        input_tokens=estimated_input_tokens,
        output_tokens=max_output_tokens,
        catalog=catalog,
    )

    if enforce and calc.cost_status == "unavailable" and require_known_price:
        raise BudgetError(
            f"Pricing metadata is unavailable for '{provider}/{model_id}' "
            "and --require-known-price is enabled.",
            code="unknown_price",
            hint="Choose a model with bundled pricing or omit --require-known-price.",
        )

    if enforce and calc.estimated_cost_usd is not None:
        ceiling = Decimal(str(max_estimated_usd_per_plan))
        if Decimal(calc.estimated_cost_usd) > ceiling:
            raise BudgetError(
                f"Conservative pre-call cost estimate (${calc.estimated_cost_usd} USD) "
                f"exceeds max_estimated_usd_per_plan (${ceiling:.2f} USD).",
                code="budget_exceeded",
                hint="Lower --max-routes or raise --max-usd within ceiling $5.00.",
            )

    display = (
        f"~${calc.estimated_cost_usd} USD max"
        if calc.estimated_cost_usd is not None
        else "cost unavailable"
    )
    return PreflightBudgetResult(
        estimated_input_tokens=estimated_input_tokens,
        max_output_tokens=max_output_tokens,
        conservative_usd=calc.estimated_cost_usd,
        cost_status=calc.cost_status,
        pricing_catalog_version=calc.pricing_catalog_version,
        display_cost=display,
    )
