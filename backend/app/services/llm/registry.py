"""Registry and settings factory for pluggable LLM providers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from app.services.llm.claude import ClaudeLLMProvider
from app.services.llm.gemini import GeminiLLMProvider
from app.services.llm.provider import LLMError, LLMProvider

ProviderFactory = Callable[..., LLMProvider]


class _LLMSettingsLike(Protocol):
    @property
    def llm_provider(self) -> str: ...

    @property
    def gemini_api_key(self) -> str | None: ...

    @property
    def gemini_model(self) -> str: ...

    @property
    def anthropic_api_key(self) -> str | None: ...

    @property
    def anthropic_model(self) -> str: ...


_REGISTRY: dict[str, ProviderFactory] = {
    "gemini": GeminiLLMProvider,
    "claude": ClaudeLLMProvider,
}


def register_provider(name: str, factory: ProviderFactory) -> None:
    """Register a custom LLM provider factory under a normalized name."""
    key = name.strip().lower()
    if not key:
        raise ValueError("Provider name must be non-empty.")
    _REGISTRY[key] = factory


def list_providers() -> list[str]:
    """Return sorted list of registered LLM provider names."""
    return sorted(_REGISTRY.keys())


def get_llm_provider(name: str = "gemini", **kwargs: Any) -> LLMProvider:
    """Instantiate a registered LLM provider by name."""
    key = name.strip().lower()
    factory = _REGISTRY.get(key)
    if factory is None:
        available = ", ".join(list_providers())
        raise ValueError(f"Unknown LLM provider {name!r}. Available: {available}")
    return factory(**kwargs)


def create_llm_provider_from_settings(
    settings: _LLMSettingsLike,
    *,
    provider_override: str | None = None,
    timeout_seconds: float = 60.0,
) -> LLMProvider:
    """Create a platform-key LLM provider from app Settings.

    Strictly gated behind ``PLATFORM_API_KEYS_ENABLED=true``. All production user
    processing must resolve credentials via ``app.services.byok.BYOKService``.
    """
    if not bool(getattr(settings, "platform_api_keys_enabled", False)):
        err = LLMError(
            "Platform API keys are disabled (PLATFORM_API_KEYS_ENABLED=false). "
            "Use BYOKService to resolve per-user credentials."
        )
        err.code = "byok_llm_required"
        err.http_status = 403
        raise err

    selected = (provider_override or settings.llm_provider).strip().lower()
    if selected == "gemini":
        return get_llm_provider(
            "gemini",
            api_key=settings.gemini_api_key or "",
            model=settings.gemini_model,
            timeout_seconds=timeout_seconds,
        )
    if selected == "claude":
        return get_llm_provider(
            "claude",
            api_key=settings.anthropic_api_key or "",
            model=settings.anthropic_model,
            timeout=timeout_seconds,
        )
    available = ", ".join(list_providers())
    raise ValueError(f"Unknown LLM provider {selected!r}. Available: {available}")
