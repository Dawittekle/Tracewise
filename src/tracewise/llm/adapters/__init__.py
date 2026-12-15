"""Provider adapter exports and factory lookup."""

from __future__ import annotations

from tracewise.core.ai import ProviderId
from tracewise.llm.adapters._schema import build_provider_json_schema
from tracewise.llm.adapters.anthropic_adapter import AnthropicAdapter
from tracewise.llm.adapters.gemini_adapter import GeminiAdapter
from tracewise.llm.adapters.openai_adapter import OpenAIAdapter
from tracewise.llm.protocol import LLMProvider


def get_provider_adapter(provider: ProviderId) -> LLMProvider:
    """Return the configured LLMProvider adapter for `provider`."""
    if provider == "openai":
        return OpenAIAdapter()
    if provider == "anthropic":
        return AnthropicAdapter()
    return GeminiAdapter()


__all__ = [
    "AnthropicAdapter",
    "GeminiAdapter",
    "OpenAIAdapter",
    "build_provider_json_schema",
    "get_provider_adapter",
]
