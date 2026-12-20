"""YouTube URL normalization and description chapter parser."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qs, urlparse

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PLAYLIST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,64}$")
_TIME_HMS_RE = re.compile(
    r"^(?:(?P<h>\d+)h)?(?:(?P<m>\d+)m)?(?:(?P<s>\d+)s?)?$",
    re.IGNORECASE,
)
_CHAPTER_LINE_RE = re.compile(
    r"^\s*[-*•]?\s*[\[\(]?(?P<ts>(?:\d{1,3}:)?\d{1,2}:\d{2})[\]\)]?"
    r"(?:\s*[-–—:|)]*\s*)(?P<title>.+?)\s*$"  # noqa: RUF001
)

_YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube-nocookie.com",
        "www.youtube-nocookie.com",
    }
)
_SHORT_HOSTS = frozenset({"youtu.be", "www.youtu.be"})


class InvalidYouTubeURLError(ValueError):
    """Raised when an input string is not a valid YouTube video or playlist URL."""


@dataclass(frozen=True, slots=True)
class ParsedYouTubeURL:
    kind: Literal["video", "playlist"]
    canonical_url: str
    video_id: str | None = None
    playlist_id: str | None = None
    start_seconds: int | None = None


@dataclass(frozen=True, slots=True)
class VideoChapter:
    index: int
    title: str
    start_seconds: int
    end_seconds: int | None = None


def parse_timestamp_param(raw: str | None) -> int | None:
    """Parse YouTube `t` / `start` query parameters like `90`, `90s`, or `1h2m3s`."""
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.isdigit():
        return int(cleaned)
    match = _TIME_HMS_RE.match(cleaned)
    if not match or not any(match.groupdict().values()):
        return None
    hours = int(match.group("h") or 0)
    minutes = int(match.group("m") or 0)
    seconds = int(match.group("s") or 0)
    return hours * 3600 + minutes * 60 + seconds


def _validate_video_id(video_id: str | None) -> str:
    if not video_id or not _VIDEO_ID_RE.match(video_id):
        raise InvalidYouTubeURLError(f"Invalid YouTube video ID: {video_id!r}")
    return video_id


def _validate_playlist_id(playlist_id: str | None) -> str:
    if not playlist_id or not _PLAYLIST_ID_RE.match(playlist_id):
        raise InvalidYouTubeURLError(f"Invalid YouTube playlist ID: {playlist_id!r}")
    return playlist_id


def parse_youtube_url(raw_url: str) -> ParsedYouTubeURL:
    """Normalize watch, youtu.be, shorts, embed, live, and playlist URLs."""
    if not raw_url or not isinstance(raw_url, str):
        raise InvalidYouTubeURLError("YouTube URL must be a non-empty string.")

    candidate = raw_url.strip()
    if "://" not in candidate:
        if ":" in candidate.split("/")[0]:
            raise InvalidYouTubeURLError(f"Unsupported URL scheme in {raw_url!r}")
        candidate = f"https://{candidate}"

    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https"):
        raise InvalidYouTubeURLError(f"Unsupported URL scheme: {parsed.scheme!r}")

    host = (parsed.hostname or "").lower()
    query = parse_qs(parsed.query)
    playlist_id = query.get("list", [None])[0]
    start_seconds = parse_timestamp_param(
        query.get("t", [None])[0] or query.get("start", [None])[0]
    )
    path_parts = [part for part in parsed.path.split("/") if part]

    if host in _SHORT_HOSTS:
        if not path_parts:
            raise InvalidYouTubeURLError("Short youtu.be URL is missing a video ID.")
        vid = _validate_video_id(path_parts[0])
        pid = _validate_playlist_id(playlist_id) if playlist_id else None
        return ParsedYouTubeURL(
            kind="video",
            canonical_url=f"https://www.youtube.com/watch?v={vid}",
            video_id=vid,
            playlist_id=pid,
            start_seconds=start_seconds,
        )

    if host not in _YOUTUBE_HOSTS:
        raise InvalidYouTubeURLError(f"Host is not YouTube: {host!r}")

    if not path_parts:
        raise InvalidYouTubeURLError("YouTube URL path is empty.")

    head = path_parts[0].lower()
    if head == "watch":
        vid = _validate_video_id(query.get("v", [None])[0])
        pid = _validate_playlist_id(playlist_id) if playlist_id else None
        return ParsedYouTubeURL(
            kind="video",
            canonical_url=f"https://www.youtube.com/watch?v={vid}",
            video_id=vid,
            playlist_id=pid,
            start_seconds=start_seconds,
        )

    if head in ("shorts", "embed", "live") and len(path_parts) >= 2:
        vid = _validate_video_id(path_parts[1])
        pid = _validate_playlist_id(playlist_id) if playlist_id else None
        return ParsedYouTubeURL(
            kind="video",
            canonical_url=f"https://www.youtube.com/watch?v={vid}",
            video_id=vid,
            playlist_id=pid,
            start_seconds=start_seconds,
        )

    if head == "playlist":
        pid = _validate_playlist_id(playlist_id)
        return ParsedYouTubeURL(
            kind="playlist",
            canonical_url=f"https://www.youtube.com/playlist?list={pid}",
            video_id=None,
            playlist_id=pid,
            start_seconds=None,
        )

    raise InvalidYouTubeURLError(f"Unrecognized YouTube URL path: {parsed.path!r}")


def _parse_clock_seconds(ts: str) -> int:
    parts = [int(p) for p in ts.split(":")]
    if len(parts) == 2:
        minutes, seconds = parts
        if seconds >= 60:
            raise ValueError(f"Chapter seconds out of range: {ts!r}")
        return minutes * 60 + seconds
    if len(parts) == 3:
        hours, minutes, seconds = parts
        if minutes >= 60 or seconds >= 60:
            raise ValueError(f"Chapter timestamp out of range: {ts!r}")
        return hours * 3600 + minutes * 60 + seconds
    raise ValueError(f"Unsupported timestamp format: {ts!r}")


def parse_chapters(
    description: str,
    duration_seconds: int | None = None,
    *,
    min_chapters: int = 2,
    require_zero_start: bool = True,
) -> list[VideoChapter]:
    """Extract ordered chapters from a YouTube video description."""
    if not description:
        return []

    raw_entries: list[tuple[int, str]] = []
    for line in description.splitlines():
        match = _CHAPTER_LINE_RE.match(line)
        if not match:
            continue
        try:
            start = _parse_clock_seconds(match.group("ts"))
        except ValueError:
            continue
        title = match.group("title").strip(" -–—:|")  # noqa: RUF001
        if not title:
            continue
        if duration_seconds is not None and start >= duration_seconds:
            continue
        raw_entries.append((start, title))

    if len(raw_entries) < min_chapters:
        return []
    if require_zero_start and raw_entries[0][0] != 0:
        return []

    # Ensure strictly increasing start timestamps.
    filtered: list[tuple[int, str]] = []
    for start, title in raw_entries:
        if filtered and start <= filtered[-1][0]:
            continue
        filtered.append((start, title))

    if len(filtered) < min_chapters:
        return []

    chapters: list[VideoChapter] = []
    for idx, (start, title) in enumerate(filtered):
        end: int | None = filtered[idx + 1][0] if idx + 1 < len(filtered) else duration_seconds
        chapters.append(
            VideoChapter(
                index=idx,
                title=title,
                start_seconds=start,
                end_seconds=end,
            )
        )
    return chapters
