"""User-scoped YouTube Data API v3 BYOK provider with lightweight validation."""

from __future__ import annotations

from collections.abc import Callable

import httpx

from app.core.crypto import sanitize_secret_text
from app.models.enums import ValidationStatus
from app.providers.base import ProviderValidationResult
from app.services.youtube.client import (
    MissingApiKeyError,
    PlaylistMetadata,
    VideoMetadata,
    YouTubeClient,
    YouTubeError,
    YouTubeQuotaExceededError,
    YouTubeTimeoutError,
)

_API_BASE = "https://www.googleapis.com/youtube/v3"
# Lightweight public video check (costs 1 quota unit) used only for key validation.
_VALIDATION_VIDEO_ID = "dQw4w9WgXcQ"


class YouTubeProvider:
    """Per-user YouTube Data API v3 client wrapper.

    Never reads global environment variables; always requires the caller's decrypted API key.
    Note: YouTube Data API v3 provides metadata/durations/chapters only — it does NOT
    grant access to third-party video transcripts.
    """

    def __init__(
        self,
        api_key: str,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 15.0,
        on_used: Callable[[], None] | None = None,
    ) -> None:
        cleaned = api_key.strip()
        if not cleaned:
            raise MissingApiKeyError(
                "No YouTube Data API key configured. Add your key in Settings -> API Providers."
            )
        self._api_key = cleaned
        self._http_client = http_client
        self._timeout = timeout
        self._on_used = on_used
        self._client = YouTubeClient(
            api_key=cleaned,
            http_client=http_client,
            timeout=timeout,
        )

    async def get_video(self, video_id: str) -> VideoMetadata:
        meta = await self._client.get_video(video_id)
        if self._on_used is not None:
            self._on_used()
        return meta

    async def get_playlist(self, playlist_id: str) -> PlaylistMetadata:
        meta = await self._client.get_playlist(playlist_id)
        if self._on_used is not None:
            self._on_used()
        return meta

    async def validate_connection(self) -> ProviderValidationResult:
        """Probe YouTube Data API v3 and classify invalid key, disabled API, or quota errors."""
        url = f"{_API_BASE}/videos"
        params = {"part": "id", "id": _VALIDATION_VIDEO_ID, "key": self._api_key}
        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    url, params=params, follow_redirects=False
                )
            else:
                async with httpx.AsyncClient(
                    timeout=self._timeout, follow_redirects=False
                ) as client:
                    response = await client.get(url, params=params)
        except httpx.TimeoutException:
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.ERROR,
                message="YouTube API validation request timed out. Try again.",
                error_code="youtube_timeout",
            )
        except httpx.HTTPError as exc:
            safe = sanitize_secret_text(str(exc), (self._api_key,))
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.ERROR,
                message=f"Could not reach YouTube Data API: {safe}",
                error_code="youtube_connection_error",
            )

        if response.status_code < 400:
            return ProviderValidationResult(
                ok=True,
                status=ValidationStatus.VALID,
                message="YouTube Data API v3 key is valid and active.",
            )

        reasons: list[str] = []
        message = ""
        try:
            err_body = response.json().get("error", {})
            message = str(err_body.get("message") or "")
            for item in err_body.get("errors") or []:
                if isinstance(item, dict) and item.get("reason"):
                    reasons.append(str(item["reason"]))
        except Exception:
            message = response.text or ""

        safe_msg = sanitize_secret_text(message, (self._api_key,))
        lower = f"{' '.join(reasons)} {safe_msg}".lower()

        if (
            "accessnotconfigured" in lower
            or "has not been used in project" in lower
            or "api has not been enabled" in lower
            or "disabled" in lower
        ):
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.API_NOT_ENABLED,
                message=(
                    "YouTube Data API v3 is not enabled for this Google Cloud project. "
                    "Enable it in Google Cloud Console and re-test."
                ),
                error_code="youtube_api_not_enabled",
            )

        if "quotaexceeded" in lower or "dailylimitexceeded" in lower or response.status_code == 429:
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.QUOTA_EXCEEDED,
                message=(
                    "Your YouTube Data API quota is currently exceeded. "
                    "Wait for quota reset or increase quota in Google Cloud Console."
                ),
                error_code="youtube_quota_exceeded",
            )

        if (
            response.status_code in (400, 401, 403)
            and (
                "keyinvalid" in lower
                or "api key not valid" in lower
                or "api_key_invalid" in lower
                or "invalid" in lower
                or "referer" in lower
                or "forbidden" in lower
            )
        ):
            return ProviderValidationResult(
                ok=False,
                status=ValidationStatus.INVALID,
                message=(
                    "YouTube rejected this API key. Verify the key value and check any "
                    "HTTP referrer / API restrictions in Google Cloud Console."
                ),
                error_code="youtube_invalid_key",
            )

        return ProviderValidationResult(
            ok=False,
            status=ValidationStatus.ERROR,
            message=f"YouTube API validation failed (HTTP {response.status_code}): {safe_msg}",
            error_code="youtube_api_error",
        )


__all__ = [
    "PlaylistMetadata",
    "VideoMetadata",
    "YouTubeError",
    "YouTubeProvider",
    "YouTubeQuotaExceededError",
    "YouTubeTimeoutError",
]
