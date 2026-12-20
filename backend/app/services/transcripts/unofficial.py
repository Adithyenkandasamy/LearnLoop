"""Disabled-by-default unofficial YouTube transcript provider adapter."""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
from typing import Any

from app.services.transcripts.provider import (
    ClearDisabledError,
    TranscriptData,
    TranscriptError,
    TranscriptProvider,
    TranscriptSegment,
    compute_transcript_hash,
)

logger = logging.getLogger(__name__)
ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV = "ENABLE_UNOFFICIAL_TRANSCRIPTS"

_DISABLED_MESSAGE = (
    "Unofficial YouTube transcript fetching is disabled by default "
    f"({ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV}!=true). Automated scraping or "
    "unofficial caption extraction may violate YouTube's Terms of Service. "
    "Use user-uploaded SRT, WebVTT, or plain text transcripts instead, or "
    f"explicitly set {ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV}=true at your own risk."
)


def is_unofficial_enabled(enabled: bool | None = None) -> bool:
    """Return True only when explicitly opted into unofficial transcripts."""
    if enabled is not None:
        return bool(enabled)
    raw = os.environ.get(ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV, "")
    return raw.strip().lower() == "true"


def _normalize_yt_entries(
    raw_entries: list[Any],
    video_id: str,
    language: str,
) -> TranscriptData:
    segments: list[TranscriptSegment] = []
    texts: list[str] = []
    for idx, entry in enumerate(raw_entries):
        if isinstance(entry, dict):
            text = str(entry.get("text", "")).replace("\n", " ").strip()
            start = float(entry["start"]) if entry.get("start") is not None else None
            duration = float(entry["duration"]) if entry.get("duration") is not None else None
        else:
            text = str(getattr(entry, "text", "")).replace("\n", " ").strip()
            raw_start = getattr(entry, "start", None)
            raw_dur = getattr(entry, "duration", None)
            start = float(raw_start) if raw_start is not None else None
            duration = float(raw_dur) if raw_dur is not None else None
        if not text:
            continue
        end = (start + duration) if (start is not None and duration is not None) else start
        segments.append(
            TranscriptSegment(
                index=idx,
                text=text,
                start_seconds=round(start, 2) if start is not None else None,
                end_seconds=round(end, 2) if end is not None else None,
            )
        )
        texts.append(text)
    if not segments:
        raise TranscriptError(f"Transcript for video '{video_id}' was empty.")
    full_text = " ".join(texts)
    last_end = max((s.end_seconds for s in segments if s.end_seconds is not None), default=None)
    return TranscriptData(
        segments=segments,
        full_text=full_text,
        has_timestamps=any(s.start_seconds is not None for s in segments),
        language=language,
        source="unofficial",
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=last_end,
    )


def _fetch_via_youtube_transcript_api(video_id: str, language: str) -> TranscriptData:
    try:
        mod = importlib.import_module("youtube_transcript_api")
    except ImportError as exc:
        raise TranscriptError(
            "Unofficial transcript extraction is enabled, but optional package "
            "'youtube-transcript-api' is not installed. Install it or upload SRT/VTT/plain text."
        ) from exc

    api_cls = getattr(mod, "YouTubeTranscriptApi", None)
    if api_cls is None:
        raise TranscriptError("Installed youtube_transcript_api does not expose expected API.")

    langs = [language, "en"] if language != "en" else ["en"]
    try:
        if hasattr(api_cls, "get_transcript"):
            entries = api_cls.get_transcript(video_id, languages=langs)
        else:
            api = api_cls()
            fetched = api.fetch(video_id, languages=langs)
            entries = list(fetched)
    except Exception as exc:
        err = TranscriptError(f"No captions available for video '{video_id}': {exc}")
        err.code = "transcript_unavailable"
        raise err from exc

    return _normalize_yt_entries(list(entries), video_id, language)


class UnofficialTranscriptProvider(TranscriptProvider):
    """Adapter gated behind ENABLE_UNOFFICIAL_TRANSCRIPTS=true using optional extractor."""

    def __init__(self, *, enabled: bool | None = None) -> None:
        self._enabled = enabled

    async def fetch(self, video_id: str, language: str = "en") -> TranscriptData:
        if not is_unofficial_enabled(self._enabled):
            raise ClearDisabledError(_DISABLED_MESSAGE)
        logger.info("Attempting transcript extraction for video %s (lang=%s)", video_id, language)
        return await asyncio.to_thread(_fetch_via_youtube_transcript_api, video_id, language)
