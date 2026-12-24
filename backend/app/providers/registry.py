"""Canonical catalog and URL safety validation for supported BYOK providers."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

from app.core.errors import ValidationError
from app.models.enums import CredentialType
from app.providers.base import ProviderSpec

PROVIDER_CATALOG: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        slug="youtube",
        display_name="YouTube Data API v3",
        credential_type=CredentialType.YOUTUBE,
        description=(
            "Fetches video and playlist metadata, durations, and chapters. "
            "Required before creating or processing YouTube courses."
        ),
        default_base_url="https://www.googleapis.com/youtube/v3",
        supports_model_discovery=False,
        supports_structured_output=False,
        recommended_role="required",
        docs_url="https://console.cloud.google.com/apis/library/youtube.googleapis.com",
        key_placeholder="AIza...",
    ),
    ProviderSpec(
        slug="gemini",
        display_name="Google Gemini",
        credential_type=CredentialType.LLM,
        description=(
            "Recommended primary provider. Supports native YouTube video URL understanding, "
            "structured JSON output, notes, quizzes, and study chat."
        ),
        supports_model_discovery=True,
        supports_video_analysis=True,
        supports_structured_output=True,
        recommended_role="primary",
        suggested_models=(
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-3.5-flash-lite",
        ),
        docs_url="https://aistudio.google.com/app/apikey",
        key_placeholder="AIza...",
    ),
    ProviderSpec(
        slug="groq",
        display_name="Groq",
        credential_type=CredentialType.LLM,
        description=(
            "Recommended fast backup provider via Groq's OpenAI-compatible API "
            "for transcript-based course generation, notes, quizzes, and chat."
        ),
        default_base_url="https://api.groq.com/openai/v1",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        recommended_role="backup",
        suggested_models=(
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ),
        docs_url="https://console.groq.com/keys",
        key_placeholder="gsk_...",
    ),
    ProviderSpec(
        slug="openai",
        display_name="OpenAI",
        credential_type=CredentialType.LLM,
        description="GPT models via the official OpenAI Chat Completions API.",
        default_base_url="https://api.openai.com/v1",
        supports_base_url_override=True,
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        docs_url="https://platform.openai.com/api-keys",
        key_placeholder="sk-...",
    ),
    ProviderSpec(
        slug="anthropic",
        display_name="Anthropic Claude",
        credential_type=CredentialType.LLM,
        description="Claude models via the official Anthropic Messages API.",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        suggested_models=(
            "claude-sonnet-4-6",
            "claude-haiku-4-5",
        ),
        docs_url="https://console.anthropic.com/settings/keys",
        key_placeholder="sk-ant-...",
    ),
    ProviderSpec(
        slug="openrouter",
        display_name="OpenRouter",
        credential_type=CredentialType.LLM,
        description="Unified OpenAI-compatible gateway across dozens of model providers.",
        default_base_url="https://openrouter.ai/api/v1",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        docs_url="https://openrouter.ai/keys",
        key_placeholder="sk-or-...",
    ),
    ProviderSpec(
        slug="deepseek",
        display_name="DeepSeek",
        credential_type=CredentialType.LLM,
        description="DeepSeek reasoning and chat models via OpenAI-compatible API.",
        default_base_url="https://api.deepseek.com/v1",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        docs_url="https://platform.deepseek.com/api_keys",
        key_placeholder="sk-...",
    ),
    ProviderSpec(
        slug="together",
        display_name="Together AI",
        credential_type=CredentialType.LLM,
        description="Open-weight models hosted on Together AI (OpenAI-compatible).",
        default_base_url="https://api.together.xyz/v1",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        docs_url="https://api.together.ai/settings/api-keys",
        key_placeholder="Paste your Together AI key",
    ),
    ProviderSpec(
        slug="mistral",
        display_name="Mistral AI",
        credential_type=CredentialType.LLM,
        description="Mistral models via the official OpenAI-compatible endpoint.",
        default_base_url="https://api.mistral.ai/v1",
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        docs_url="https://console.mistral.ai/api-keys",
        key_placeholder="Paste your Mistral API key",
    ),
    ProviderSpec(
        slug="openai_compatible",
        display_name="Custom OpenAI-Compatible",
        credential_type=CredentialType.LLM,
        description=(
            "Connect any OpenAI-compatible HTTPS endpoint (e.g., LiteLLM, vLLM, "
            "self-hosted gateway) with a custom base URL and model ID."
        ),
        requires_base_url=True,
        supports_base_url_override=True,
        supports_model_discovery=True,
        supports_video_analysis=False,
        supports_structured_output=True,
        key_placeholder="Paste endpoint API key",
    ),
)

_PROVIDER_BY_SLUG: dict[str, ProviderSpec] = {p.slug: p for p in PROVIDER_CATALOG}


def get_provider_spec(slug: str) -> ProviderSpec:
    """Look up a supported provider spec by normalized slug."""
    key = slug.strip().lower()
    if key == "claude":
        key = "anthropic"
    spec = _PROVIDER_BY_SLUG.get(key)
    if spec is None:
        supported = ", ".join(sorted(_PROVIDER_BY_SLUG))
        raise ValidationError(
            f"Unsupported provider '{slug}'. Supported providers: {supported}.",
            code="unsupported_provider",
        )
    return spec


def list_provider_specs(
    credential_type: CredentialType | None = None,
) -> list[ProviderSpec]:
    """List supported BYOK providers, optionally filtered by credential type."""
    if credential_type is None:
        return list(PROVIDER_CATALOG)
    return [p for p in PROVIDER_CATALOG if p.credential_type == credential_type]


def validate_custom_base_url(
    raw_url: str,
    *,
    is_production: bool = False,
) -> tuple[str, str]:
    """Validate and normalize a custom provider base URL (returns normalized_url, display_host).

    Enforces SSRF protections against metadata/private IPs in production and requires
    HTTPS in production.
    """
    cleaned = raw_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValidationError(
            "Base URL must be a valid HTTP(S) URL (e.g., https://api.example.com/v1).",
            code="invalid_base_url",
        )
    if parsed.username or parsed.password:
        raise ValidationError(
            "Base URL must not include embedded credentials.",
            code="invalid_base_url",
        )
    if is_production and parsed.scheme != "https":
        raise ValidationError(
            "Custom base URLs must use HTTPS in production.",
            code="insecure_base_url",
        )

    host = parsed.hostname.lower()
    if host in ("169.254.169.254", "metadata.google.internal", "metadata"):
        raise ValidationError(
            "Base URL host is not allowed.",
            code="forbidden_base_url",
        )

    if is_production:
        if host in ("localhost", "localhost.localdomain"):
            raise ValidationError(
                "Localhost base URLs are not allowed in production.",
                code="forbidden_base_url",
            )
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None and (
            ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
        ):
            raise ValidationError(
                "Private or internal IP addresses are not allowed for base URLs in production.",
                code="forbidden_base_url",
            )

    display_host = f"{parsed.scheme}://{parsed.netloc}"
    return cleaned, display_host
