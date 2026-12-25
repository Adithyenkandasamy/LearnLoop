"""YouTube Data API v3 client with distinct typed error mapping."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.services.youtube.url_parser import VideoChapter, parse_chapters

_API_BASE = "https://www.googleapis.com/youtube/v3"
_ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


class YouTubeError(Exception):
    """Base error for YouTube metadata operations."""

    code: str = "youtube_error"
    http_status: int = 502

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class MissingApiKeyError(YouTubeError):
    code = "youtube_api_key_missing"
    http_status = 503


class PrivateVideoError(YouTubeError):
    code = "youtube_video_private"
    http_status = 403


class DeletedVideoError(YouTubeError):
    code = "youtube_video_deleted"
    http_status = 404


class RegionBlockedError(YouTubeError):
    code = "youtube_video_region_blocked"
    http_status = 451


class LiveVideoError(YouTubeError):
    code = "youtube_video_live"
    http_status = 422


class AgeRestrictedError(YouTubeError):
    code = "youtube_video_age_restricted"
    http_status = 403


class PlaylistNotFoundError(YouTubeError):
    code = "youtube_playlist_not_found"
    http_status = 404


class YouTubeQuotaExceededError(YouTubeError):
    code = "youtube_quota_exceeded"
    http_status = 429


class YouTubeAPIError(YouTubeError):
    code = "youtube_api_error"
    http_status = 502


class YouTubeTimeoutError(YouTubeAPIError):
    code = "youtube_timeout"
    http_status = 504


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    video_id: str
    title: str
    description: str
    channel_title: str
    duration_seconds: int
    thumbnail_url: str | None = None
    published_at: str | None = None
    chapters: list[VideoChapter] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PlaylistItemMetadata:
    video_id: str
    title: str
    position: int
    thumbnail_url: str | None = None


@dataclass(frozen=True, slots=True)
class PlaylistMetadata:
    playlist_id: str
    title: str
    description: str
    channel_title: str
    published_at: str | None = None
    items: list[PlaylistItemMetadata] = field(default_factory=list)


def parse_iso8601_duration(duration: str) -> int:
    """Parse YouTube ISO-8601 duration strings (e.g. `PT1H2M3S`) into seconds."""
    if not duration:
        return 0
    match = _ISO_DURATION_RE.match(duration)
    if not match:
        raise ValueError(f"Invalid ISO-8601 duration: {duration!r}")
    days = int(match.group("days") or 0)
    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    seconds = int(match.group("seconds") or 0)
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def _pick_thumbnail(snippet: dict[str, Any]) -> str | None:
    thumbs = snippet.get("thumbnails") or {}
    for key in ("maxres", "standard", "high", "medium", "default"):
        entry = thumbs.get(key)
        if isinstance(entry, dict) and entry.get("url"):
            return str(entry["url"])
    return None


class YouTubeClient:
    """Async YouTube Data API v3 client using httpx."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 15.0,
    ) -> None:
        if api_key is not None:
            resolved: str | None = api_key
        else:
            # Guard implicit env fallback behind PLATFORM_API_KEYS_ENABLED (BYOK-only by default).
            from app.core.config import get_settings

            resolved = (
                os.environ.get("YOUTUBE_API_KEY")
                if get_settings().platform_api_keys_enabled
                else None
            )
        self._api_key = resolved.strip() if resolved else ""
        self._http_client = http_client
        self._timeout = timeout

    def _require_key(self) -> str:
        if not self._api_key:
            raise MissingApiKeyError(
                "YOUTUBE_API_KEY is not configured. Set YOUTUBE_API_KEY to fetch metadata."
            )
        return self._api_key

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        key = self._require_key()
        full_params = {**params, "key": key}
        url = f"{_API_BASE}/{path}"
        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    url, params=full_params, follow_redirects=False
                )
            else:
                async with httpx.AsyncClient(
                    timeout=self._timeout, follow_redirects=False
                ) as client:
                    response = await client.get(url, params=full_params)
        except httpx.TimeoutException as exc:
            raise YouTubeTimeoutError(
                f"YouTube API request timed out after {self._timeout:.0f}s."
            ) from exc
        except httpx.HTTPError as exc:
            safe = str(exc).replace(key, "[REDACTED]") if key else str(exc)
            raise YouTubeAPIError(f"YouTube API network request failed: {safe}") from exc

        if response.status_code >= 400:
            self._raise_for_api_error(response)
        return dict(response.json())

    @staticmethod
    def _raise_for_api_error(response: httpx.Response) -> None:
        reasons: list[str] = []
        message = f"YouTube API request failed with HTTP {response.status_code}."
        try:
            payload = response.json()
            err = payload.get("error") or {}
            if err.get("message"):
                message = str(err["message"])
            for detail in err.get("errors") or []:
                if isinstance(detail, dict) and detail.get("reason"):
                    reasons.append(str(detail["reason"]))
        except ValueError:
            pass

        if any(
            r in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded") for r in reasons
        ):
            raise YouTubeQuotaExceededError(message)
        if any(r in ("keyInvalid", "keyExpired", "accessNotConfigured") for r in reasons):
            raise MissingApiKeyError(message)
        if any(r in ("playlistNotFound",) for r in reasons):
            raise PlaylistNotFoundError(message)
        if any(r in ("playlistItemsNotAccessible",) for r in reasons):
            raise PrivateVideoError(message)
        raise YouTubeAPIError(message)

    async def get_video(
        self,
        video_id: str,
        *,
        region_code: str | None = None,
    ) -> VideoMetadata:
        data = await self._get(
            "videos",
            {
                "part": "snippet,contentDetails,status,liveStreamingDetails",
                "id": video_id,
            },
        )
        items = data.get("items") or []
        if not items:
            raise DeletedVideoError(
                f"Video '{video_id}' was deleted, does not exist, or is unavailable."
            )

        item = items[0]
        status = item.get("status") or {}
        snippet = item.get("snippet") or {}
        details = item.get("contentDetails") or {}
        live_details = item.get("liveStreamingDetails") or {}

        upload_status = status.get("uploadStatus")
        if upload_status == "deleted":
            raise DeletedVideoError(f"Video '{video_id}' was deleted.")
        if upload_status in ("rejected", "failed"):
            raise YouTubeAPIError(
                f"Video '{video_id}' is unavailable (uploadStatus={upload_status})."
            )
        if status.get("privacyStatus") == "private":
            raise PrivateVideoError(f"Video '{video_id}' is private.")

        live_broadcast = snippet.get("liveBroadcastContent")
        is_ongoing_live = live_broadcast in ("live", "upcoming") or (
            bool(live_details.get("actualStartTime")) and not live_details.get("actualEndTime")
        )
        if is_ongoing_live:
            raise LiveVideoError(f"Video '{video_id}' is a live stream or upcoming premiere.")

        rating = details.get("contentRating") or {}
        if rating.get("ytRating") == "ytAgeRestricted":
            raise AgeRestrictedError(f"Video '{video_id}' is age-restricted.")

        if region_code:
            upper_region = region_code.upper()
            restriction = details.get("regionRestriction") or {}
            blocked = [str(r).upper() for r in (restriction.get("blocked") or [])]
            allowed = restriction.get("allowed")
            if upper_region in blocked:
                raise RegionBlockedError(
                    f"Video '{video_id}' is blocked in region '{upper_region}'."
                )
            if isinstance(allowed, list):
                allowed_upper = [str(r).upper() for r in allowed]
                if allowed_upper and upper_region not in allowed_upper:
                    raise RegionBlockedError(
                        f"Video '{video_id}' is not available in region '{upper_region}'."
                    )

        duration_seconds = parse_iso8601_duration(str(details.get("duration") or ""))
        description = str(snippet.get("description") or "")
        chapters = parse_chapters(description, duration_seconds=duration_seconds or None)

        return VideoMetadata(
            video_id=video_id,
            title=str(snippet.get("title") or ""),
            description=description,
            channel_title=str(snippet.get("channelTitle") or ""),
            duration_seconds=duration_seconds,
            thumbnail_url=_pick_thumbnail(snippet),
            published_at=snippet.get("publishedAt"),
            chapters=chapters,
        )

    async def get_playlist(
        self,
        playlist_id: str,
        *,
        max_items: int = 50,
    ) -> PlaylistMetadata:
        meta_data = await self._get(
            "playlists",
            {"part": "snippet,status", "id": playlist_id},
        )
        meta_items = meta_data.get("items") or []
        if not meta_items:
            raise PlaylistNotFoundError(f"Playlist '{playlist_id}' was not found.")
        p_status = meta_items[0].get("status") or {}
        if p_status.get("privacyStatus") == "private":
            raise PrivateVideoError(f"Playlist '{playlist_id}' is private.")
        p_snippet = meta_items[0].get("snippet") or {}

        collected: list[PlaylistItemMetadata] = []
        page_token: str | None = None
        while len(collected) < max_items:
            params: dict[str, Any] = {
                "part": "snippet,contentDetails",
                "playlistId": playlist_id,
                "maxResults": min(50, max_items - len(collected)),
            }
            if page_token:
                params["pageToken"] = page_token
            page = await self._get("playlistItems", params)
            for row in page.get("items") or []:
                row_snippet = row.get("snippet") or {}
                row_details = row.get("contentDetails") or {}
                vid = row_details.get("videoId") or (row_snippet.get("resourceId") or {}).get(
                    "videoId"
                )
                if not vid:
                    continue
                collected.append(
                    PlaylistItemMetadata(
                        video_id=str(vid),
                        title=str(row_snippet.get("title") or ""),
                        position=int(row_snippet.get("position", len(collected))),
                        thumbnail_url=_pick_thumbnail(row_snippet),
                    )
                )
            page_token = page.get("nextPageToken")
            if not page_token:
                break

        return PlaylistMetadata(
            playlist_id=playlist_id,
            title=str(p_snippet.get("title") or ""),
            description=str(p_snippet.get("description") or ""),
            channel_title=str(p_snippet.get("channelTitle") or ""),
            published_at=p_snippet.get("publishedAt"),
            items=collected,
        )
