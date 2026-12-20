"""Transcript provider interfaces, normalized models, and format parsers."""

from app.services.transcripts.parsers import (
    detect_and_parse,
    parse_plain_text,
    parse_srt,
    parse_transcript,
    parse_vtt,
)
from app.services.transcripts.provider import (
    ClearDisabledError,
    TranscriptData,
    TranscriptError,
    TranscriptFormat,
    TranscriptParseError,
    TranscriptProvider,
    TranscriptSegment,
    compute_transcript_hash,
)
from app.services.transcripts.unofficial import (
    ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV,
    UnofficialTranscriptProvider,
    is_unofficial_enabled,
)

__all__ = [
    "ENABLE_UNOFFICIAL_TRANSCRIPTS_ENV",
    "ClearDisabledError",
    "TranscriptData",
    "TranscriptError",
    "TranscriptFormat",
    "TranscriptParseError",
    "TranscriptProvider",
    "TranscriptSegment",
    "UnofficialTranscriptProvider",
    "compute_transcript_hash",
    "detect_and_parse",
    "is_unofficial_enabled",
    "parse_plain_text",
    "parse_srt",
    "parse_transcript",
    "parse_vtt",
]
