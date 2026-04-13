from __future__ import annotations

from functools import lru_cache

from src.config import Settings
from src.llm.base import LLMProvider
from src.llm.claude_provider import ClaudeProvider
from src.llm.openai_provider import OpenAIProvider


@lru_cache
def get_settings() -> Settings:
    settings = Settings.load()
    settings.ensure_dirs()
    return settings


def get_llm_provider(settings: Settings | None = None, provider_override: str | None = None) -> LLMProvider:
    if settings is None:
        settings = get_settings()

    provider_name = provider_override or settings.llm_provider

    if provider_name == "claude":
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set in environment.")
        return ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.llm_model)
    elif provider_name == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not set in environment.")
        return OpenAIProvider(api_key=settings.openai_api_key, model=settings.llm_model)
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}. Use 'claude' or 'openai'.")


def get_vision_provider(settings: Settings | None = None, provider_override: str | None = None) -> LLMProvider:
    """Get a provider configured for vision tasks (uses vision_model)."""
    if settings is None:
        settings = get_settings()

    provider_name = provider_override or settings.llm_provider

    if provider_name == "claude":
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set in environment.")
        return ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.vision_model)
    elif provider_name == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not set in environment.")
        return OpenAIProvider(api_key=settings.openai_api_key, model=settings.vision_model)
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}. Use 'claude' or 'openai'.")
