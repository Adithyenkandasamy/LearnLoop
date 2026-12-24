"""OpenAI LLM provider preset."""

from __future__ import annotations

import httpx

from app.providers.llm.openai_compatible import OpenAICompatibleBYOKProvider

OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


class OpenAIBYOKProvider(OpenAICompatibleBYOKProvider):
    """OpenAI Chat Completions provider using the user's own OpenAI API key."""

    provider_slug = "openai"

    def __init__(
        self,
        api_key: str,
        *,
        model: str = DEFAULT_OPENAI_MODEL,
        base_url: str | None = None,
        timeout_seconds: float = 90.0,
        http_client: httpx.AsyncClient | None = None,
        enforce_ssrf: bool = False,
    ) -> None:
        super().__init__(
            api_key,
            base_url=base_url or OPENAI_BASE_URL,
            model=model,
            provider_slug="openai",
            provider_label="OpenAI",
            timeout_seconds=timeout_seconds,
            http_client=http_client,
            enforce_ssrf=enforce_ssrf,
        )
