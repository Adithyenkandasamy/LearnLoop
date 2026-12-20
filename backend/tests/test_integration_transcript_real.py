"""Real-world messy YouTube SRT, VTT, and plain-text transcript integration tests."""

from __future__ import annotations

from itertools import pairwise

import pytest
from app.services.pipeline import chunk_transcript, verify_quiz_question
from app.services.pipeline.types import QuizQuestionCandidate
from app.services.transcripts import (
    TranscriptParseError,
    detect_and_parse,
    parse_plain_text,
    parse_srt,
    parse_vtt,
)


def test_messy_youtube_auto_vtt_with_bom_inline_tags_entities_and_rolling_cues() -> None:
    raw_vtt = (
        "\ufeffWEBVTT\r\n"
        "Kind: captions\r\n"
        "Language: en\r\n"
        "\r\n"
        "STYLE\r\n"
        "::cue { color: #fff; }\r\n"
        "\r\n"
        "NOTE auto-generated captions exported from YouTube\r\n"
        "\r\n"
        "00:00:00.080 --> 00:00:02.400 align:start position:0%\r\n"
        "Welcome to R&amp;D<00:00:00.900><c> systems</c><00:00:01.400><c> design</c>\r\n"
        "\r\n"
        "00:00:02.400 --> 00:00:02.410 align:start position:0%\r\n"
        "Welcome to R&amp;D systems design\r\n"
        "\r\n"
        "00:00:02.410 --> 00:00:05.200 align:start position:0%\r\n"
        "systems design\r\n"
        "it&#39;s about &lt;latency&gt; &amp;&nbsp;scale\r\n"
        "\r\n"
        "00:00:05.200 --> 00:00:08.750 align:start position:0%\r\n"
        "it&#39;s about &lt;latency&gt; &amp;&nbsp;scale\r\n"
        "and fault tolerance\r\n"
        "\r\n"
        "01:05:30.500 --> 01:05:34.000\r\n"
        "One hour mark &quot;checkpoint&quot;!\r\n"
    )

    data = detect_and_parse(raw_vtt, filename="lecture.vtt")
    assert data.has_timestamps is True
    assert data.source == "vtt"
    assert len(data.segments) == 4

    assert data.segments[0].start_seconds == 0.08
    assert data.segments[0].end_seconds == 2.41  # collapsed exact duplicate
    assert data.segments[0].text == "Welcome to R&D systems design"

    # Rolling suffix/prefix overlap trimmed while preserving literal <latency> and entities.
    assert data.segments[1].start_seconds == 2.41
    assert data.segments[1].text == "it's about <latency> & scale"
    assert data.segments[2].start_seconds == 5.2
    assert data.segments[2].text == "and fault tolerance"

    assert data.segments[3].start_seconds == 3930.5
    assert data.segments[3].end_seconds == 3934.0
    assert data.segments[3].text == 'One hour mark "checkpoint"!'
    assert data.duration_seconds == 3934.0


def test_messy_srt_with_bom_crlf_html_entities_and_multiline_cues() -> None:
    raw_srt = (
        "\ufeff1\r\n"
        "00:00:01,250 --> 00:00:04,500\r\n"
        "<i>Let&#39;s</i> compare O(n&sup2;)\r\n"
        "vs O(n log n) &amp; memory.\r\n"
        "\r\n"
        "2\r\n"
        "00:59:58,000 --> 01:00:02,125\r\n"
        "<b>Key rule:</b> measure before optimizing.\r\n"
    )

    data = parse_srt(raw_srt)
    assert data.has_timestamps is True
    assert data.source == "srt"
    assert len(data.segments) == 2
    assert data.segments[0].start_seconds == 1.25
    assert data.segments[0].end_seconds == 4.5
    assert data.segments[0].text == "Let's compare O(n²) vs O(n log n) & memory."
    assert data.segments[1].start_seconds == 3598.0
    assert data.segments[1].end_seconds == 3602.125
    assert data.duration_seconds == 3602.125


def test_plain_text_never_fabricates_timestamps_even_with_numbers() -> None:
    raw = (
        "In 2024 we tested 60 minute study blocks.\r\n\r\n"
        "Around 15 minutes in, learners paused to take notes on gradient descent.\r\n"
    )
    data = parse_plain_text(raw)
    assert data.has_timestamps is False
    assert data.duration_seconds is None
    assert all(s.start_seconds is None and s.end_seconds is None for s in data.segments)


def test_invalid_out_of_range_caption_timestamps_raise() -> None:
    bad_srt = "1\n00:00:75,000 --> 00:00:80,000\nInvalid seconds.\n"
    with pytest.raises(TranscriptParseError):
        parse_srt(bad_srt)

    bad_vtt = "WEBVTT\n\n01:65:00.000 --> 01:66:00.000\nInvalid minutes.\n"
    with pytest.raises(TranscriptParseError):
        parse_vtt(bad_vtt)


def test_8h_transcript_chunking_and_cross_segment_quiz_verification() -> None:
    # ~8-hour lecture: 1,440 cues x 20s each = 28,800s, ~85-95k estimated tokens.
    from app.services.transcripts import TranscriptData, TranscriptSegment, compute_transcript_hash

    sentence = (
        "Gradient descent updates model weights proportionally to the negative gradient "
        "of the loss function using a tuned step size across mini batches. "
    )
    filler = sentence * 2  # ~260 chars (~65 tokens) per 20s cue -> ~93.6k tokens total
    segments = [
        TranscriptSegment(
            index=i,
            text=f"Segment {i}: {filler}".strip(),
            start_seconds=float(i * 20),
            end_seconds=float((i + 1) * 20),
        )
        for i in range(1440)
    ]
    full_text = " ".join(s.text for s in segments)
    tx = TranscriptData(
        segments=segments,
        full_text=full_text,
        has_timestamps=True,
        language="en",
        source="vtt",
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=28_800.0,
    )

    chunks = chunk_transcript(tx, target_tokens=13_500, max_tokens=15_000, overlap_ratio=0.08)
    assert 6 <= len(chunks) <= 12
    assert all(c.estimated_tokens <= 15_500 for c in chunks)
    # Full coverage from 0s to 28,800s with overlapping adjacent chunks.
    assert chunks[0].start_seconds == 0.0
    assert chunks[-1].end_seconds == 28_800.0
    for prev_chunk, next_chunk in pairwise(chunks):
        assert next_chunk.overlap_start_segment_index is not None
        assert next_chunk.segments[0].index < prev_chunk.segments[-1].index

    # Verify a quote spanning 4 short cues (indices 500..503) resolves to segment 500 (10000.0s).
    short_segs = [
        TranscriptSegment(0, "First we prepare the input tensor", 0.0, 2.0),
        TranscriptSegment(1, "then we apply layer normalization", 2.0, 4.0),
        TranscriptSegment(2, "followed by multi head self attention", 4.0, 6.0),
        TranscriptSegment(3, "and finally the residual projection", 6.0, 8.0),
    ]
    short_tx = TranscriptData(
        segments=short_segs,
        full_text=" ".join(s.text for s in short_segs),
        has_timestamps=True,
        language="en",
        source="vtt",
        transcript_hash=compute_transcript_hash(" ".join(s.text for s in short_segs)),
        duration_seconds=8.0,
    )
    candidate = QuizQuestionCandidate(
        question="What follows layer normalization?",
        options=["Multi-head self-attention", "Batch dropout"],
        correct_index=0,
        explanation="Stated directly across cues 0-3.",
        evidence_quote=(
            "First we prepare the input tensor then we apply layer normalization "
            "followed by multi head self attention and finally the residual projection"
        ),
        evidence_timestamp=0.0,
    )
    verified = verify_quiz_question(candidate, short_tx, topic_start=0.0, topic_end=10.0)
    assert verified.verified is True
    assert verified.evidence_timestamp == 0.0
