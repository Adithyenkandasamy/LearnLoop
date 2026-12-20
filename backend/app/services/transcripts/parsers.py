"""Parsers for SRT, WebVTT, and plain text transcripts (no fabricated timestamps)."""

from __future__ import annotations

import html
import re
from typing import Literal

from app.services.transcripts.provider import (
    TranscriptData,
    TranscriptParseError,
    TranscriptSegment,
    compute_transcript_hash,
)

_SRT_TIME_RE = re.compile(
    r"^\s*(?P<start>(?:\d+:)?\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*"
    r"(?P<end>(?:\d+:)?\d{2}:\d{2}[.,]\d{1,3})(?:\s+.*)?$"
)
_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_SPACE_RE = re.compile(r"[ \t\xa0]+")
_BLANK_SPLIT_RE = re.compile(r"\n{2,}")


def _clean_cue_text(raw: str) -> str:
    # Strip inline caption tags (e.g. <00:01:02.340><c>word</c>) BEFORE unescaping
    # HTML entities so literal &lt;expr&gt; stays intact while &amp;/&#39; decode.
    text = html.unescape(_TAG_RE.sub("", raw))
    lines = [_MULTI_SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    return " ".join(line for line in lines if line)


def _trim_rolling_overlap(prev_text: str, next_text: str) -> str:
    """Remove duplicated suffix/prefix word overlap from rolling auto-VTT cues."""
    prev_words = prev_text.split()
    next_words = next_text.split()
    max_overlap = min(len(prev_words), len(next_words))
    for k in range(max_overlap, 1, -1):
        if prev_words[-k:] == next_words[:k]:
            return " ".join(next_words[k:]).strip()
    return next_text


def _timestamp_to_seconds(ts: str) -> float:
    normalized = ts.strip().replace(",", ".")
    parts = normalized.split(":")
    if len(parts) == 2:
        minutes, seconds = int(parts[0]), float(parts[1])
        if seconds >= 60:
            raise TranscriptParseError(f"Caption seconds out of range: {ts!r}")
        return round(minutes * 60 + seconds, 3)
    if len(parts) == 3:
        hours, minutes, seconds = int(parts[0]), int(parts[1]), float(parts[2])
        if minutes >= 60 or seconds >= 60:
            raise TranscriptParseError(f"Caption timestamp out of range: {ts!r}")
        return round(hours * 3600 + minutes * 60 + seconds, 3)
    raise TranscriptParseError(f"Unsupported caption timestamp: {ts!r}")


def _build_timestamped_data(
    segments: list[TranscriptSegment],
    *,
    language: str,
    source: str,
) -> TranscriptData:
    if not segments:
        raise TranscriptParseError(f"No valid {source.upper()} caption cues found.")
    full_text = " ".join(seg.text for seg in segments)
    last_end = max((s.end_seconds for s in segments if s.end_seconds is not None), default=None)
    return TranscriptData(
        segments=segments,
        full_text=full_text,
        has_timestamps=True,
        language=language,
        source=source,
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=last_end,
    )


def _parse_cue_blocks(
    content: str,
    *,
    is_vtt: bool,
    language: str,
) -> TranscriptData:
    normalized = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = _BLANK_SPLIT_RE.split(normalized.strip())
    segments: list[TranscriptSegment] = []

    for block in blocks:
        lines = [line for line in block.split("\n") if line.strip() != ""]
        if not lines:
            continue
        first_upper = lines[0].strip().upper()
        if is_vtt and (
            first_upper.startswith("WEBVTT")
            or first_upper.startswith("NOTE")
            or first_upper.startswith("STYLE")
            or first_upper.startswith("REGION")
        ):
            continue

        time_idx: int | None = None
        time_match: re.Match[str] | None = None
        for i, line in enumerate(lines[:2]):
            match = _SRT_TIME_RE.match(line)
            if match:
                time_idx = i
                time_match = match
                break

        if time_idx is None or time_match is None:
            continue

        start = _timestamp_to_seconds(time_match.group("start"))
        end = _timestamp_to_seconds(time_match.group("end"))
        if end < start:
            continue
        text = _clean_cue_text("\n".join(lines[time_idx + 1 :]))
        if not text:
            continue

        # Collapse exact duplicate or rolling-line overlap typical of YouTube auto-VTT.
        if (
            segments
            and segments[-1].end_seconds is not None
            and start <= segments[-1].end_seconds
        ):
            prev = segments[-1]
            if prev.text == text:
                segments[-1] = TranscriptSegment(
                    index=prev.index,
                    text=prev.text,
                    start_seconds=prev.start_seconds,
                    end_seconds=max(prev.end_seconds or end, end),
                )
                continue
            if is_vtt:
                trimmed = _trim_rolling_overlap(prev.text, text)
                if not trimmed:
                    segments[-1] = TranscriptSegment(
                        index=prev.index,
                        text=prev.text,
                        start_seconds=prev.start_seconds,
                        end_seconds=max(prev.end_seconds or end, end),
                    )
                    continue
                text = trimmed

        segments.append(
            TranscriptSegment(
                index=len(segments),
                text=text,
                start_seconds=start,
                end_seconds=end,
            )
        )

    return _build_timestamped_data(
        segments,
        language=language,
        source="vtt" if is_vtt else "srt",
    )


def parse_srt(content: str, *, language: str = "en") -> TranscriptData:
    """Parse an SRT subtitle file into normalized timestamped segments."""
    if not content or not content.strip():
        raise TranscriptParseError("SRT content is empty.")
    return _parse_cue_blocks(content, is_vtt=False, language=language)


def parse_vtt(content: str, *, language: str = "en") -> TranscriptData:
    """Parse a WebVTT subtitle file into normalized timestamped segments."""
    if not content or not content.strip():
        raise TranscriptParseError("VTT content is empty.")
    return _parse_cue_blocks(content, is_vtt=True, language=language)


def parse_plain_text(content: str, *, language: str = "en") -> TranscriptData:
    """Parse plain text transcript WITHOUT fabricating timestamps."""
    if not content or not content.strip():
        raise TranscriptParseError("Plain text transcript is empty.")

    normalized = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    raw_parts = [p.strip() for p in _BLANK_SPLIT_RE.split(normalized) if p.strip()]
    if len(raw_parts) == 1 and "\n" in raw_parts[0]:
        raw_parts = [line.strip() for line in raw_parts[0].splitlines() if line.strip()]

    segments: list[TranscriptSegment] = []
    for part in raw_parts:
        cleaned = _MULTI_SPACE_RE.sub(" ", part.replace("\n", " ")).strip()
        if not cleaned:
            continue
        segments.append(
            TranscriptSegment(
                index=len(segments),
                text=cleaned,
                start_seconds=None,
                end_seconds=None,
            )
        )

    if not segments:
        raise TranscriptParseError("Plain text transcript contains no usable text.")

    full_text = "\n\n".join(seg.text for seg in segments)
    return TranscriptData(
        segments=segments,
        full_text=full_text,
        has_timestamps=False,
        language=language,
        source="plain_text",
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=None,
    )


def parse_transcript(
    content: str,
    fmt: Literal["srt", "vtt", "plain_text"],
    *,
    language: str = "en",
) -> TranscriptData:
    """Dispatch transcript parsing by explicit format."""
    if fmt == "srt":
        return parse_srt(content, language=language)
    if fmt == "vtt":
        return parse_vtt(content, language=language)
    if fmt == "plain_text":
        return parse_plain_text(content, language=language)
    raise TranscriptParseError(f"Unsupported transcript format: {fmt!r}")


def detect_and_parse(
    content: str,
    *,
    filename: str | None = None,
    language: str = "en",
) -> TranscriptData:
    """Detect SRT/VTT/plain text from filename or header and parse accordingly."""
    stripped = content.lstrip("\ufeff").lstrip()
    lower_name = (filename or "").lower()
    if lower_name.endswith(".vtt") or stripped.startswith("WEBVTT"):
        return parse_vtt(content, language=language)
    if lower_name.endswith(".srt") or "-->" in stripped[:500]:
        return parse_srt(content, language=language)
    return parse_plain_text(content, language=language)
