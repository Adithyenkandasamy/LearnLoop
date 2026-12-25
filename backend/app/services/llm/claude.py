"""Anthropic Claude LLM provider — never fakes output when API key is missing."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.services.llm.provider import (
    LLMOutputParseError,
    LLMProvider,
    LLMProviderError,
    LLMResult,
    MissingApiKeyError,
    TokenUsage,
)

T = TypeVar("T", bound=BaseModel)

DEFAULT_CLAUDE_MODEL = "claude-sonnet-4-6"
_STRUCTURED_TOOL_NAME = "emit_structured_output"


def _map_anthropic_error(exc: Exception) -> LLMProviderError:
    """Translate Anthropic SDK exceptions into typed LearnLoop LLM errors."""
    import anthropic

    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        err = LLMProviderError(f"Anthropic authentication/permission failed: {exc}")
        err.code = "llm_auth_failed"
        err.http_status = 502
        return err
    if isinstance(exc, anthropic.RateLimitError):
        err = LLMProviderError(f"Anthropic rate limit exceeded: {exc}")
        err.code = "llm_rate_limited"
        err.http_status = 429
        return err
    if isinstance(exc, anthropic.APITimeoutError):
        err = LLMProviderError(f"Anthropic request timed out: {exc}")
        err.code = "llm_timeout"
        err.http_status = 504
        return err
    if isinstance(exc, anthropic.APIConnectionError):
        err = LLMProviderError(f"Could not reach Anthropic API: {exc}")
        err.code = "llm_connection_error"
        err.http_status = 503
        return err
    if isinstance(exc, anthropic.APIStatusError):
        err = LLMProviderError(f"Anthropic API error (HTTP {exc.status_code}): {exc}")
        err.code = "llm_provider_error"
        err.http_status = 502
        return err
    return LLMProviderError(f"Anthropic request failed: {exc}")


def _extract_usage(raw_usage: Any) -> TokenUsage:
    if raw_usage is None:
        return TokenUsage()
    return TokenUsage(
        input_tokens=int(getattr(raw_usage, "input_tokens", 0) or 0),
        output_tokens=int(getattr(raw_usage, "output_tokens", 0) or 0),
        cache_read_tokens=int(getattr(raw_usage, "cache_read_input_tokens", 0) or 0),
        cache_creation_tokens=int(getattr(raw_usage, "cache_creation_input_tokens", 0) or 0),
    )


class ClaudeLLMProvider(LLMProvider):
    """Anthropic Messages API provider with forced tool-use structured output."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        model: str | None = None,
        timeout: float = 60.0,
        max_retries: int = 2,
        client: Any | None = None,
    ) -> None:
        if api_key is not None:
            resolved_key: str | None = api_key
        else:
            # Guard implicit env fallback behind PLATFORM_API_KEYS_ENABLED (BYOK-only by default).
            from app.core.config import get_settings

            resolved_key = (
                os.environ.get("ANTHROPIC_API_KEY")
                if get_settings().platform_api_keys_enabled
                else None
            )
        self._api_key = resolved_key.strip() if resolved_key else ""
        resolved_model = model or os.environ.get("ANTHROPIC_MODEL") or DEFAULT_CLAUDE_MODEL
        self._model = resolved_model.strip()
        self._timeout = timeout
        self._max_retries = max_retries
        self._client = client

    @property
    def model_name(self) -> str:
        return self._model

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self._api_key:
            raise MissingApiKeyError(
                "ANTHROPIC_API_KEY is not configured. Set ANTHROPIC_API_KEY to enable "
                "AI course generation and the grounded course assistant."
            )
        import anthropic

        self._client = anthropic.AsyncAnthropic(
            api_key=self._api_key,
            timeout=self._timeout,
            max_retries=self._max_retries,
        )
        return self._client

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        client = self._get_client()
        # Note: anthropic 2.23.x removed `temperature` from AsyncMessages.create/stream.
        _ = temperature
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
            "tools": [
                {
                    "name": _STRUCTURED_TOOL_NAME,
                    "description": (
                        f"Emit the validated {schema.__name__} JSON payload strictly "
                        "matching the schema."
                    ),
                    "input_schema": schema.model_json_schema(),
                }
            ],
            "tool_choice": {"type": "tool", "name": _STRUCTURED_TOOL_NAME},
        }
        if system:
            kwargs["system"] = system

        try:
            response = await client.messages.create(**kwargs)
        except MissingApiKeyError:
            raise
        except Exception as exc:
            raise _map_anthropic_error(exc) from exc

        payload: Any = None
        for block in getattr(response, "content", []) or []:
            if (
                getattr(block, "type", None) == "tool_use"
                and getattr(block, "name", None) == _STRUCTURED_TOOL_NAME
            ):
                payload = getattr(block, "input", None)
                break

        if payload is None:
            raise LLMOutputParseError(
                f"Claude did not return tool '{_STRUCTURED_TOOL_NAME}' for {schema.__name__}."
            )

        try:
            validated = schema.model_validate(payload)
        except ValidationError as exc:
            raise LLMOutputParseError(
                f"Structured output failed {schema.__name__} validation: {exc}"
            ) from exc

        return LLMResult(
            value=validated,
            model=getattr(response, "model", self._model),
            usage=_extract_usage(getattr(response, "usage", None)),
            stop_reason=getattr(response, "stop_reason", None),
        )

    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        client = self._get_client()
        _ = temperature
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        try:
            response = await client.messages.create(**kwargs)
        except MissingApiKeyError:
            raise
        except Exception as exc:
            raise _map_anthropic_error(exc) from exc

        parts = [
            str(getattr(block, "text", ""))
            for block in (getattr(response, "content", []) or [])
            if getattr(block, "type", None) == "text"
        ]
        return LLMResult(
            value="".join(parts).strip(),
            model=getattr(response, "model", self._model),
            usage=_extract_usage(getattr(response, "usage", None)),
            stop_reason=getattr(response, "stop_reason", None),
        )

    async def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        client = self._get_client()
        _ = temperature
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        try:
            async with client.messages.stream(**kwargs) as stream:
                async for delta in stream.text_stream:
                    if delta:
                        yield delta
        except MissingApiKeyError:
            raise
        except Exception as exc:
            raise _map_anthropic_error(exc) from exc
