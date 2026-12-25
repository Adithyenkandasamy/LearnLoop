"""Base interfaces and metadata types for BYOK LLM and YouTube providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import TypeVar

from pydantic import BaseModel

from app.models.enums import CredentialType, ValidationStatus
from app.services.llm.provider import LLMProvider, LLMResult

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class ModelInfo:
    """Normalized model metadata returned by provider model discovery."""

    id: str
    display_name: str
    context_window: int | None = None
    supports_structured_output: bool = True
    supports_video_url: bool = False


@dataclass(frozen=True, slots=True)
class ProviderValidationResult:
    """Result of a lightweight connection/credential validation probe."""

    ok: bool
    status: ValidationStatus
    message: str
    error_code: str | None = None
    available_models: list[ModelInfo] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """Catalog metadata describing a supported BYOK provider."""

    slug: str
    display_name: str
    credential_type: CredentialType
    description: str
    default_base_url: str | None = None
    requires_base_url: bool = False
    supports_base_url_override: bool = False
    supports_model_discovery: bool = True
    supports_video_analysis: bool = False
    supports_structured_output: bool = True
    recommended_role: str | None = None
    suggested_models: tuple[str, ...] = ()
    docs_url: str | None = None
    key_placeholder: str = "Paste your API key"


class BaseBYOKLLMProvider(LLMProvider, ABC):
    """Extended provider contract adding validation, model discovery, and identity."""

    provider_slug: str

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the active model."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        """Unified text generation alias for BYOK provider callers."""

    @abstractmethod
    async def validate_connection(self) -> ProviderValidationResult:
        """Probe the provider API with minimal or zero token usage."""

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """Discover available models for this user's credential (empty if unsupported)."""

    @abstractmethod
    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]: ...

    @abstractmethod
    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]: ...

    @abstractmethod
    def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]: ...
