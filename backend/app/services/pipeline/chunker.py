"""Overlapping token-budget transcript chunker (12-15k tokens, 5-10% overlap)."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.transcripts.provider import TranscriptData, TranscriptSegment


@dataclass(frozen=True, slots=True)
class TranscriptChunk:
    index: int
    segments: list[TranscriptSegment]
    text: str
    estimated_tokens: int
    start_seconds: float | None = None
    end_seconds: float | None = None
    overlap_start_segment_index: int | None = None


def estimate_tokens(text: str) -> int:
    """Deterministic ~4 chars/token estimate for budget planning."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def format_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS or H:MM:SS."""
    total = max(0, round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_segment_line(segment: TranscriptSegment, *, has_timestamps: bool) -> str:
    """Render one transcript segment with clock time and exact integer seconds."""
    if has_timestamps and segment.start_seconds is not None:
        total_s = max(0, round(segment.start_seconds))
        return f"[{format_timestamp(segment.start_seconds)} | {total_s}s] {segment.text}"
    return segment.text


def _build_chunk(
    chunk_index: int,
    segments: list[TranscriptSegment],
    *,
    has_timestamps: bool,
    overlap_start_segment_index: int | None,
) -> TranscriptChunk:
    lines = [format_segment_line(s, has_timestamps=has_timestamps) for s in segments]
    text = "\n".join(lines)
    start_ts = segments[0].start_seconds if has_timestamps else None
    end_ts = segments[-1].end_seconds if has_timestamps else None
    if has_timestamps and end_ts is None:
        end_ts = segments[-1].start_seconds
    return TranscriptChunk(
        index=chunk_index,
        segments=segments,
        text=text,
        estimated_tokens=estimate_tokens(text),
        start_seconds=start_ts,
        end_seconds=end_ts,
        overlap_start_segment_index=overlap_start_segment_index,
    )


def chunk_transcript(
    transcript: TranscriptData,
    *,
    target_tokens: int = 13_500,
    max_tokens: int = 15_000,
    overlap_ratio: float = 0.08,
) -> list[TranscriptChunk]:
    """Split a transcript into overlapping chunks aligned to segment boundaries."""
    if not transcript.segments:
        return []
    if not (0.05 <= overlap_ratio <= 0.10):
        raise ValueError("overlap_ratio must be between 0.05 and 0.10 (5%-10%).")
    if target_tokens <= 0 or max_tokens < target_tokens:
        raise ValueError("Require 0 < target_tokens <= max_tokens.")

    segments = transcript.segments
    seg_tokens = [
        estimate_tokens(format_segment_line(s, has_timestamps=transcript.has_timestamps)) + 1
        for s in segments
    ]
    overlap_budget = max(1, int(target_tokens * overlap_ratio))

    chunks: list[TranscriptChunk] = []
    start = 0
    total = len(segments)
    overlap_marker: int | None = None

    while start < total:
        end = start
        token_sum = 0
        while end < total:
            next_cost = seg_tokens[end]
            if end > start and token_sum + next_cost > max_tokens:
                break
            token_sum += next_cost
            end += 1
            if token_sum >= target_tokens and end < total:
                break

        chunk_segs = segments[start:end]
        chunks.append(
            _build_chunk(
                chunk_index=len(chunks),
                segments=chunk_segs,
                has_timestamps=transcript.has_timestamps,
                overlap_start_segment_index=overlap_marker,
            )
        )

        if end >= total:
            break

        # Walk backward from `end` to select 5-10% overlap ending right before next chunk.
        overlap_acc = 0
        next_start = end
        while next_start > start + 1 and overlap_acc < overlap_budget:
            prev_cost = seg_tokens[next_start - 1]
            if overlap_acc > 0 and overlap_acc + prev_cost > overlap_budget * 1.25:
                break
            overlap_acc += prev_cost
            next_start -= 1

        overlap_marker = segments[next_start].index if next_start < end else None
        start = next_start

    return chunks
