"""Curated provider capability registry and lazy SDK availability checks."""

from __future__ import annotations

import importlib.util

from tracewise.core.ai import ProviderCapability, ProviderId
from tracewise.core.errors import ProviderError

SUPPORTED_PROVIDERS: tuple[ProviderId, ...] = ("openai", "anthropic", "gemini")

DEFAULT_MODELS: dict[ProviderId, str] = {
    "openai": "gpt-5.4-mini",
    "anthropic": "claude-sonnet-4-6",
    "gemini": "gemini-2.5-flash",
}

_PROVIDER_MODULE_NAMES: dict[ProviderId, str] = {
    "openai": "openai",
    "anthropic": "anthropic",
    "gemini": "google.genai",
}

_PROVIDER_INSTALL_EXTRAS: dict[ProviderId, str] = {
    "openai": "ai-openai",
    "anthropic": "ai-anthropic",
    "gemini": "ai-gemini",
}

PROVIDER_PRIVACY_NOTICES: dict[ProviderId, str] = {
    "openai": (
        "Uses OpenAI Responses API with store=False; API inputs/outputs are not used for "
        "training by default (subject to OpenAI commercial data controls)."
    ),
    "anthropic": (
        "Uses stateless Anthropic Messages API; commercial API payloads are not used for "
        "training by default."
    ),
    "gemini": (
        "Requires GEMINI_API_KEY (restricted Gemini Auth Key; unrestricted legacy keys are "
        "rejected). Gemini Free-tier payloads may be used by Google to improve products; use "
        "a Paid-tier project for private applications."
    ),
}

_CAPABILITY_CATALOG: tuple[ProviderCapability, ...] = (
    ProviderCapability(
        provider="openai",
        model_id="gpt-5.4",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=400_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="openai",
        model_id="gpt-5.4-mini",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=400_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="openai",
        model_id="gpt-5.4-nano",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=400_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="anthropic",
        model_id="claude-sonnet-4-6",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=200_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="anthropic",
        model_id="claude-haiku-4-5",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=200_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="anthropic",
        model_id="claude-opus-4-6",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=200_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="gemini",
        model_id="gemini-2.5-pro",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=1_000_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="gemini",
        model_id="gemini-2.5-flash",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=1_000_000,
        max_output_tokens=16_384,
    ),
    ProviderCapability(
        provider="gemini",
        model_id="gemini-2.5-flash-lite",
        supports_structured_outputs=True,
        supports_prompt_caching=True,
        supports_reasoning_tokens=True,
        max_input_tokens=1_000_000,
        max_output_tokens=16_384,
    ),
)


def list_provider_capabilities(provider: ProviderId | None = None) -> list[ProviderCapability]:
    """Return curated model capabilities, optionally filtered by provider."""
    if provider is None:
        return list(_CAPABILITY_CATALOG)
    return [cap for cap in _CAPABILITY_CATALOG if cap.provider == provider]


def get_provider_capability(provider: ProviderId, model_id: str) -> ProviderCapability | None:
    """Look up curated capability metadata for a provider/model pair."""
    for cap in _CAPABILITY_CATALOG:
        if cap.provider == provider and cap.model_id == model_id:
            return cap
    return None


def default_model_for_provider(provider: ProviderId) -> str:
    """Return the default curated model ID for the given provider."""
    return DEFAULT_MODELS[provider]


def resolve_pinned_model(provider: ProviderId, model_id: str | None) -> ProviderCapability:
    """Resolve and validate a pinned model capability, rejecting floating/unknown aliases."""
    chosen = model_id.strip() if model_id else DEFAULT_MODELS[provider]
    if "latest" in chosen.lower():
        raise ProviderError(
            f"Floating model alias '{chosen}' is rejected; use a pinned model ID.",
            code="unsupported_model",
            hint="Run `tracewise ai providers` to see supported pinned models.",
        )
    cap = get_provider_capability(provider, chosen)
    if cap is None or cap.deprecated:
        supported = ", ".join(c.model_id for c in list_provider_capabilities(provider))
        raise ProviderError(
            f"Model '{chosen}' is not in Tracewise's pinned catalog for '{provider}'.",
            code="unsupported_model",
            hint=f"Supported {provider} models: {supported}",
        )
    return cap


def is_sdk_installed(provider: ProviderId) -> bool:
    """Return True if the optional SDK package for `provider` is importable."""
    module_name = _PROVIDER_MODULE_NAMES[provider]
    try:
        return importlib.util.find_spec(module_name) is not None
    except ModuleNotFoundError:
        return False


def sdk_install_hint(provider: ProviderId) -> str:
    """Return the installation command for a provider's optional extra."""
    extra = _PROVIDER_INSTALL_EXTRAS[provider]
    return f"uv sync --extra {extra}  # or: pip install 'tracewise[{extra}]'"


def get_provider_privacy_notice(provider: ProviderId) -> str:
    """Return provider-specific data retention and tier privacy notice."""
    return PROVIDER_PRIVACY_NOTICES[provider]


def require_sdk_installed(provider: ProviderId) -> None:
    """Fail closed with a clear ProviderError if the provider SDK is missing."""
    if not is_sdk_installed(provider):
        raise ProviderError(
            f"Optional SDK for provider '{provider}' is not installed. "
            f"Install it with: {sdk_install_hint(provider)}",
            hint=f"Run `{sdk_install_hint(provider)}` to enable '{provider}'.",
        )
