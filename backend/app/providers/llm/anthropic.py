"""Anthropic Claude BYOK adapter wrapping existing ClaudeLLMProvider."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.core.crypto import sanitize_secret_text
from app.models.enums import ValidationStatus
from app.providers.base import BaseBYOKLLMProvider, ModelInfo, ProviderValidationResult
from app.services.llm.claude import DEFAULT_CLAUDE_MODEL, ClaudeLLMProvider
from app.services.llm.provider import LLMResult, MissingApiKeyError

T = TypeVar("T", bound=BaseModel)

_ANTHROPIC_API_BASE = "https://api.anthropic.com/v1"
_ANTHROPIC_VERSION = "2023-06-01"


class AnthropicBYOKProvider(BaseBYOKLLMProvider):
    """Strict user-scoped Anthropic provider (never reads global env keys)."""

    provider_slug = "anthropic"

    def __init__(
        self,
        api_key: str,
        *,
        model: str = DEFAULT_CLAUDE_MODEL,
        timeout_seconds: float = 60.0,
        http_client: httpx.AsyncClient | None = None,
        client: Any | None = None,
    ) -> None:
        cleaned = api_key.strip()
        if not cleaned:
            raise MissingApiKeyError(
                "No Anthropic API key configured. Add your key in Settings -> API Providers."
            )
        self._api_key = cleaned
        self._http_client = http_client
        self._timeout = timeout_seconds
        self._inner = ClaudeLLMProvider(
            api_key=cleaned,
            model=model,
            timeout=timeout_seconds,
            client=client,
        )

    @property
    def model_name(self) -> str:
        return self._inner.model_name

    async def generate(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        return await self.generate_text(
            prompt, system=system, max_tokens=max_tokens, temperature=temperature
        )

    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        return await self._inner.generate_text(
            prompt, system=system, max_tokens=max_tokens, temperature=temperature
        )

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        return await self._inner.generate_structured(
            schema, prompt, system=system, max_tokens=max_tokens, temperature=temperature
        )

    def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        return self._inner.stream_text(
            prompt, system=system, max_tokens=max_tokens, temperature=temperature
        )

    async def _fetch_models_raw(self) -> httpx.Response:
        url = f"{_ANTHROPIC_API_BASE}/models"
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": _ANTHROPIC_VERSION,
        }
        if self._http_client is not None:
            return await self._http_client.get(url, headers=headers, follow_redirects=False)
        async with httpx.AsyncClient(
            timeout=min(self._timeout, 20.0), follow_redirects=False
        ) as client:
            return await client.get(url, headers=headers)

    @staticmethod
    def _parse_models(payload: dict[str, Any]) -> list[ModelInfo]:
        models: list[ModelInfo] = []
        for entry in payload.get("data") or []:
            if not isinstance(entry, dict):
                continue
            model_id = str(entry.get("id") or "").strip()
            if not model_id:
                continue
            display = str(entry.get("display_name") or model_id)
            models.append(
                ModelInfo(
                    id=model_id,
                    display_name=display,
                    supports_structured_output=True,
                    supports_video_url=False,
                )
            )
        return models

    async def list_models(self) -> list[ModelInfo]:
        try:
            response = await asyncio.wait_for(self._fetch_models_raw(), timeout=20.0)
        except Exception:
            return []
        if response.status_code >= 400:
            return []
        try:
            return self._parse_models(response.json())
        except Exception:
            return []

    async def validate_connection(self) -> ProviderValidationResult:
        try:
            response = await asyncio.wait_for(self._fetch_models_raw(), timeout=20.0)
        except (httpx.TimeoutException, TimeoutError):
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.ERROR,
                message="Anthropic validation request timed out. Please retry.",
                error_code="llm_timeout",
            )
        except httpx.HTTPError as exc:
            safe = sanitize_secret_text(str(exc), (self._api_key,))
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.ERROR,
                message=f"Could not reach Anthropic API: {safe}",
                error_code="llm_connection_error",
            )

        if response.status_code < 400:
            models = self._parse_models(response.json())
            return ProviderValidationResult(
                ok=True,
                status=ValidationStatus.VALID,
                message=f"Connected to Anthropic ({len(models)} models available).",
                available_models=models,
            )

        if response.status_code in (401, 403):
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.INVALID,
                message="Anthropic rejected this API key. Verify the key in Anthropic Console.",
                error_code="llm_auth_failed",
            )
        if response.status_code == 429:
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.QUOTA_EXCEEDED,
                message="Anthropic rate limit or quota exceeded for this key.",
                error_code="llm_quota_exceeded",
            )
        safe_body = sanitize_secret_text(response.text or "", (self._api_key,))
        return ProviderValidationResult(
            ok=False,
            status=ValidationStatus.ERROR,
            message=f"Anthropic validation failed (HTTP {response.status_code}): {safe_body[:200]}",
            error_code="llm_provider_error",
        )
