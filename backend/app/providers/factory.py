"""Factory for instantiating user-scoped BYOK providers and bounded fallback wrapper."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel

from app.core.errors import ValidationError
from app.providers.base import BaseBYOKLLMProvider
from app.providers.llm.anthropic import AnthropicBYOKProvider
from app.providers.llm.gemini import GeminiBYOKProvider
from app.providers.llm.groq import GroqBYOKProvider
from app.providers.llm.openai import OpenAIBYOKProvider
from app.providers.llm.openai_compatible import OpenAICompatibleBYOKProvider
from app.providers.registry import get_provider_spec
from app.services.llm.provider import LLMError, LLMResult, TokenUsage

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)

# Strict fallback rules:
# - Allow fallback ONLY on transient availability/timeout/connection errors.
# - NEVER fallback on invalid credentials (llm_auth_failed / llm_api_key_missing),
#   billing/quota exhaustion (llm_quota_exceeded), rate-limit exhaustion, or policy blocks.
FALLBACK_TRANSIENT_CODES = frozenset(
    {"llm_high_demand", "llm_timeout", "llm_connection_error"}
)

UsageRecorder = Callable[
    [str, str, str, TokenUsage | None, str, bool, str | None],
    None,
]


def create_byok_llm_provider(
    provider_slug: str,
    *,
    api_key: str,
    model: str | None = None,
    base_url: str | None = None,
    timeout_seconds: float = 90.0,
    http_client: httpx.AsyncClient | None = None,
    enforce_ssrf: bool = False,
) -> BaseBYOKLLMProvider:
    """Instantiate a concrete BYOK LLM provider from decrypted user credentials."""
    spec = get_provider_spec(provider_slug)
    resolved_model = (model or (spec.suggested_models[0] if spec.suggested_models else "")).strip()
    if not resolved_model:
        raise ValidationError(
            f"Please specify a model ID for {spec.display_name}.",
            code="model_required",
        )

    if spec.slug == "gemini":
        return GeminiBYOKProvider(
            api_key=api_key,
            model=resolved_model,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
        )
    if spec.slug == "anthropic":
        return AnthropicBYOKProvider(
            api_key=api_key,
            model=resolved_model,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
        )
    if spec.slug == "groq":
        return GroqBYOKProvider(
            api_key=api_key,
            model=resolved_model,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
            enforce_ssrf=enforce_ssrf,
        )
    if spec.slug == "openai":
        return OpenAIBYOKProvider(
            api_key=api_key,
            model=resolved_model,
            base_url=base_url,
            timeout_seconds=timeout_seconds,
            http_client=http_client,
            enforce_ssrf=enforce_ssrf,
        )

    resolved_base_url = (base_url or spec.default_base_url or "").strip()
    if not resolved_base_url:
        raise ValidationError(
            f"{spec.display_name} requires a custom base URL.",
            code="base_url_required",
        )
    return OpenAICompatibleBYOKProvider(
        api_key=api_key,
        base_url=resolved_base_url,
        model=resolved_model,
        provider_slug=spec.slug,
        provider_label=spec.display_name,
        timeout_seconds=timeout_seconds,
        http_client=http_client,
        enforce_ssrf=enforce_ssrf,
    )


def _classify_usage_status(exc: LLMError) -> str:
    if exc.code in ("llm_auth_failed", "llm_api_key_missing"):
        return "auth_failed"
    if exc.code in ("llm_rate_limited", "llm_quota_exceeded"):
        return "rate_limited"
    return "error"


class FallbackBYOKLLMProvider(BaseBYOKLLMProvider):
    """Wraps a user's primary LLM with bounded retries, optional backup fallback, and usage logs.

    NEVER uses any platform/developer-owned credentials.
    """

    def __init__(
        self,
        primary: BaseBYOKLLMProvider,
        *,
        backup: BaseBYOKLLMProvider | None = None,
        fallback_enabled: bool = True,
        operation: str = "generation",
        max_primary_attempts: int = 2,
        usage_recorder: UsageRecorder | None = None,
    ) -> None:
        self._primary = primary
        self._backup = backup
        self._fallback_enabled = fallback_enabled and backup is not None
        self._operation = operation
        self._max_primary_attempts = max(1, min(max_primary_attempts, 2))
        self._usage_recorder = usage_recorder
        self.provider_slug = primary.provider_slug
        self.last_provider_used: str = primary.provider_slug
        self.last_model_used: str = primary.model_name
        self.last_used_fallback: bool = False

    @property
    def model_name(self) -> str:
        return self._primary.model_name

    @property
    def supports_video_url(self) -> bool:
        return hasattr(self._primary, "generate_structured_from_video")

    def _record(
        self,
        provider_slug: str,
        model_name: str,
        usage: TokenUsage | None,
        status: str,
        used_fallback: bool,
        error_code: str | None = None,
        operation_override: str | None = None,
    ) -> None:
        if self._usage_recorder is None:
            return
        try:
            self._usage_recorder(
                provider_slug,
                model_name,
                operation_override or self._operation,
                usage,
                status,
                used_fallback,
                error_code,
            )
        except Exception:
            logger.exception("Failed to record BYOK usage log")

    def _can_fallback(self, exc: LLMError) -> bool:
        return (
            self._fallback_enabled
            and self._backup is not None
            and exc.code in FALLBACK_TRANSIENT_CODES
        )

    async def validate_connection(self) -> object:  # type: ignore[override]
        return await self._primary.validate_connection()

    async def list_models(self) -> list[object]:  # type: ignore[override]
        return await self._primary.list_models()  # type: ignore[return-value]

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
        last_exc: LLMError | None = None
        for attempt in range(self._max_primary_attempts):
            try:
                res = await self._primary.generate_text(
                    prompt, system=system, max_tokens=max_tokens, temperature=temperature
                )
                self.last_provider_used = self._primary.provider_slug
                self.last_model_used = res.model
                self.last_used_fallback = False
                self._record(
                    self._primary.provider_slug, res.model, res.usage, "success", False
                )
                return res
            except LLMError as exc:
                last_exc = exc
                self._record(
                    self._primary.provider_slug,
                    self._primary.model_name,
                    None,
                    _classify_usage_status(exc),
                    False,
                    exc.code,
                )
                if (
                    attempt + 1 < self._max_primary_attempts
                    and exc.code in FALLBACK_TRANSIENT_CODES
                ):
                    continue
                break

        assert last_exc is not None
        if self._can_fallback(last_exc) and self._backup is not None:
            logger.warning(
                "Primary provider %s failed (%s); falling back to backup %s",
                self._primary.provider_slug,
                last_exc.code,
                self._backup.provider_slug,
            )
            try:
                res = await self._backup.generate_text(
                    prompt, system=system, max_tokens=max_tokens, temperature=temperature
                )
                self.last_provider_used = self._backup.provider_slug
                self.last_model_used = res.model
                self.last_used_fallback = True
                self._record(
                    self._backup.provider_slug, res.model, res.usage, "success", True
                )
                return res
            except LLMError as fb_exc:
                self._record(
                    self._backup.provider_slug,
                    self._backup.model_name,
                    None,
                    _classify_usage_status(fb_exc),
                    True,
                    fb_exc.code,
                )
                raise fb_exc from last_exc
        raise last_exc

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        op_name = f"structured:{schema.__name__}"[:64]
        last_exc: LLMError | None = None
        for attempt in range(self._max_primary_attempts):
            try:
                res = await self._primary.generate_structured(
                    schema, prompt, system=system, max_tokens=max_tokens, temperature=temperature
                )
                self.last_provider_used = self._primary.provider_slug
                self.last_model_used = res.model
                self.last_used_fallback = False
                self._record(
                    self._primary.provider_slug,
                    res.model,
                    res.usage,
                    "success",
                    False,
                    operation_override=op_name,
                )
                return res
            except LLMError as exc:
                last_exc = exc
                self._record(
                    self._primary.provider_slug,
                    self._primary.model_name,
                    None,
                    _classify_usage_status(exc),
                    False,
                    exc.code,
                    operation_override=op_name,
                )
                if (
                    attempt + 1 < self._max_primary_attempts
                    and exc.code in FALLBACK_TRANSIENT_CODES
                ):
                    continue
                break

        assert last_exc is not None
        if self._can_fallback(last_exc) and self._backup is not None:
            logger.warning(
                "Primary provider %s failed (%s) on %s; falling back to backup %s",
                self._primary.provider_slug,
                last_exc.code,
                op_name,
                self._backup.provider_slug,
            )
            try:
                res = await self._backup.generate_structured(
                    schema, prompt, system=system, max_tokens=max_tokens, temperature=temperature
                )
                self.last_provider_used = self._backup.provider_slug
                self.last_model_used = res.model
                self.last_used_fallback = True
                self._record(
                    self._backup.provider_slug,
                    res.model,
                    res.usage,
                    "success",
                    True,
                    operation_override=op_name,
                )
                return res
            except LLMError as fb_exc:
                self._record(
                    self._backup.provider_slug,
                    self._backup.model_name,
                    None,
                    _classify_usage_status(fb_exc),
                    True,
                    fb_exc.code,
                    operation_override=op_name,
                )
                raise fb_exc from last_exc
        raise last_exc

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
        video_fn = getattr(self._primary, "generate_structured_from_video", None)
        if video_fn is None:
            err = LLMError(
                f"Your primary provider ({self._primary.provider_slug}) does not support native "
                "YouTube video analysis. Switch your primary provider to Google Gemini in "
                "Settings -> API Providers, or upload a transcript."
            )
            err.code = "llm_video_provider_required"
            err.http_status = 422
            raise err

        op_name = f"video:{schema.__name__}"[:64]
        try:
            res: LLMResult[T] = await video_fn(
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
            self.last_provider_used = self._primary.provider_slug
            self.last_model_used = res.model
            self.last_used_fallback = False
            self._record(
                self._primary.provider_slug,
                res.model,
                res.usage,
                "success",
                False,
                operation_override=op_name,
            )
            return res
        except LLMError as exc:
            self._record(
                self._primary.provider_slug,
                self._primary.model_name,
                None,
                _classify_usage_status(exc),
                False,
                exc.code,
                operation_override=op_name,
            )
            raise

    async def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        emitted = False
        try:
            async for delta in self._primary.stream_text(
                prompt, system=system, max_tokens=max_tokens, temperature=temperature
            ):
                emitted = True
                yield delta
            self.last_provider_used = self._primary.provider_slug
            self.last_model_used = self._primary.model_name
            self.last_used_fallback = False
            self._record(
                self._primary.provider_slug,
                self._primary.model_name,
                None,
                "success",
                False,
            )
        except LLMError as exc:
            self._record(
                self._primary.provider_slug,
                self._primary.model_name,
                None,
                _classify_usage_status(exc),
                False,
                exc.code,
            )
            # Only fallback before emitting any tokens to avoid garbling the stream.
            if not emitted and self._can_fallback(exc) and self._backup is not None:
                logger.warning(
                    "Primary stream %s failed before output (%s); falling back to %s",
                    self._primary.provider_slug,
                    exc.code,
                    self._backup.provider_slug,
                )
                try:
                    async for delta in self._backup.stream_text(
                        prompt, system=system, max_tokens=max_tokens, temperature=temperature
                    ):
                        yield delta
                    self.last_provider_used = self._backup.provider_slug
                    self.last_model_used = self._backup.model_name
                    self.last_used_fallback = True
                    self._record(
                        self._backup.provider_slug,
                        self._backup.model_name,
                        None,
                        "success",
                        True,
                    )
                    return
                except LLMError as fb_exc:
                    self._record(
                        self._backup.provider_slug,
                        self._backup.model_name,
                        None,
                        _classify_usage_status(fb_exc),
                        True,
                        fb_exc.code,
                    )
                    raise fb_exc from exc
            raise
