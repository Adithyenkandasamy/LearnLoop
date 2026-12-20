"""Transcript provider ABC, normalized segments, and deterministic hashing."""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

TranscriptFormat = Literal["srt", "vtt", "plain_text", "unofficial"]

_WHITESPACE_RE = re.compile(r"\s+")


class TranscriptError(Exception):
    """Base error for transcript parsing and fetching."""

    code: str = "transcript_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class TranscriptParseError(TranscriptError):
    code = "transcript_parse_error"


class ClearDisabledError(TranscriptError):
    """Raised when unofficial transcript extraction is disabled by policy."""

    code = "unofficial_transcripts_disabled"


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    index: int
    text: str
    start_seconds: float | None = None
    end_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class TranscriptData:
    segments: list[TranscriptSegment]
    full_text: str
    has_timestamps: bool
    language: str
    source: str
    transcript_hash: str
    duration_seconds: float | None = None


def compute_transcript_hash(text: str) -> str:
    """Compute a deterministic SHA-256 hash over normalized transcript text."""
    normalized = _WHITESPACE_RE.sub(" ", text).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class TranscriptProvider(ABC):
    """Abstract interface for fetching normalized video transcripts."""

    @abstractmethod
    async def fetch(self, video_id: str, language: str = "en") -> TranscriptData:
        """Fetch and return normalized transcript data for the given video."""
