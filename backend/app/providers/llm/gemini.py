"""Google Gemini BYOK adapter wrapping existing GeminiLLMProvider."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.core.crypto import sanitize_secret_text
from app.models.enums import ValidationStatus
from app.providers.base import BaseBYOKLLMProvider, ModelInfo, ProviderValidationResult
from app.services.llm.gemini import GeminiLLMProvider
from app.services.llm.provider import LLMResult, MissingApiKeyError

T = TypeVar("T", bound=BaseModel)

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiBYOKProvider(BaseBYOKLLMProvider):
    """Strict user-scoped Gemini provider (never reads global env keys)."""

    provider_slug = "gemini"

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "gemini-2.5-flash",
        timeout_seconds: float = 120.0,
        http_client: httpx.AsyncClient | None = None,
        client: Any | None = None,
    ) -> None:
        cleaned = api_key.strip()
        if not cleaned:
            raise MissingApiKeyError(
                "No Gemini API key configured. Add your key in Settings -> API Providers."
            )
        self._api_key = cleaned
        self._http_client = http_client
        self._timeout = timeout_seconds
        self._inner = GeminiLLMProvider(
            api_key=cleaned,
            model=model,
            client=client,
            timeout_seconds=timeout_seconds,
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

    async def generate_structured_from_video(
        self,
        schema: type[T],
        video_url: str,
        prompt: str,
        system: str | None = None,
        *,
        start_seconds: int | None = None,
        end_seconds: int | None = None,
        fps: float | None = None,
        max_tokens: int = 8192,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        return await self._inner.generate_structured_from_video(
            schema,
            video_url,
            prompt,
            system=system,
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            fps=fps,
            max_tokens=max_tokens,
            temperature=temperature,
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
        url = f"{_GEMINI_API_BASE}/models"
        params = {"key": self._api_key, "pageSize": "100"}
        if self._http_client is not None:
            return await self._http_client.get(url, params=params, follow_redirects=False)
        async with httpx.AsyncClient(
            timeout=min(self._timeout, 20.0), follow_redirects=False
        ) as client:
            return await client.get(url, params=params)

    @staticmethod
    def _parse_models(payload: dict[str, Any]) -> list[ModelInfo]:
        models: list[ModelInfo] = []
        for entry in payload.get("models") or []:
            if not isinstance(entry, dict):
                continue
            methods = entry.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            raw_name = str(entry.get("name") or "")
            model_id = raw_name.removeprefix("models/").strip()
            if not model_id or "embedding" in model_id or "imagen" in model_id:
                continue
            display = str(entry.get("displayName") or model_id)
            ctx_raw = entry.get("inputTokenLimit")
            ctx = int(ctx_raw) if isinstance(ctx_raw, int) else None
            models.append(
                ModelInfo(
                    id=model_id,
                    display_name=display,
                    context_window=ctx,
                    supports_structured_output=True,
                    supports_video_url=model_id.startswith("gemini-"),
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
                message="Gemini validation request timed out. Please retry.",
                error_code="llm_timeout",
            )
        except httpx.HTTPError as exc:
            safe = sanitize_secret_text(str(exc), (self._api_key,))
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.ERROR,
                message=f"Could not reach Gemini API: {safe}",
                error_code="llm_connection_error",
            )

        if response.status_code < 400:
            models = self._parse_models(response.json())
            return ProviderValidationResult(
                ok=True,
                status=ValidationStatus.VALID,
                message=f"Connected to Google Gemini ({len(models)} models available).",
                available_models=models,
            )

        safe_body = sanitize_secret_text(response.text or "", (self._api_key,))
        lower = safe_body.lower()
        if response.status_code == 429 or "resource_exhausted" in lower or "quota" in lower:
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.QUOTA_EXCEEDED,
                message="Gemini API quota or rate limit exceeded for this key.",
                error_code="llm_quota_exceeded",
            )
        if response.status_code in (400, 401, 403) or "api_key_invalid" in lower:
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.INVALID,
                message="Gemini rejected this API key. Verify the key from Google AI Studio.",
                error_code="llm_auth_failed",
            )
        return ProviderValidationResult(
            ok=False,
            status=ValidationStatus.ERROR,
            message=f"Gemini validation failed (HTTP {response.status_code}): {safe_body[:200]}",
            error_code="llm_provider_error",
        )
