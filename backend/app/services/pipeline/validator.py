"""Deterministic boundary snapping, outline validation, and quiz evidence checks."""

from __future__ import annotations

import re
from typing import Literal

from app.services.pipeline.types import (
    QuizQuestionCandidate,
    ReconciledOutline,
    ValidatedSubtopic,
    ValidatedTopic,
    ValidationIssue,
    ValidationResult,
    VerifiedQuizQuestion,
)
from app.services.transcripts.provider import TranscriptData, TranscriptSegment

_NORM_RE = re.compile(r"[^a-z0-9\s]+")
_SPACE_RE = re.compile(r"\s+")


def _normalize_text(text: str) -> str:
    return _SPACE_RE.sub(" ", _NORM_RE.sub(" ", text.lower())).strip()


def snap_timestamp_to_segments(
    ts: float,
    segments: list[TranscriptSegment],
    edge: Literal["start", "end"],
    *,
    max_snap_seconds: float = 30.0,
) -> float:
    """Snap a candidate timestamp deterministically to the nearest segment edge."""
    candidates: list[float] = []
    for seg in segments:
        val = seg.start_seconds if edge == "start" else (seg.end_seconds or seg.start_seconds)
        if val is not None:
            candidates.append(val)
    if not candidates:
        return ts
    nearest = min(candidates, key=lambda c: (abs(c - ts), c))
    if abs(nearest - ts) <= max_snap_seconds:
        return nearest
    return ts


def _has_cycle(graph: dict[str, list[str]]) -> bool:
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs(node: str) -> bool:
        st = state.get(node, 0)
        if st == 1:
            return True
        if st == 2:
            return False
        state[node] = 1
        for dep in graph.get(node, []):
            if dfs(dep):
                return True
        state[node] = 2
        return False

    return any(dfs(node) for node in graph)


def validate_and_snap_outline(
    outline: ReconciledOutline,
    transcript: TranscriptData,
    *,
    video_duration_seconds: float | None = None,
    coverage_tolerance_seconds: float = 10.0,
) -> ValidationResult:
    """Snap timestamps to transcript edges and verify structure & coverage."""
    issues: list[ValidationIssue] = []
    if not outline.topics:
        issues.append(
            ValidationIssue(
                severity="error",
                code="empty_outline",
                message="Outline contains no topics.",
            )
        )
        return ValidationResult(
            is_valid=False,
            has_timestamps=transcript.has_timestamps,
            topics=[],
            issues=issues,
        )

    effective_duration = video_duration_seconds
    if effective_duration is None and transcript.has_timestamps:
        effective_duration = transcript.duration_seconds

    validated_topics: list[ValidatedTopic] = []
    title_to_id: dict[str, str] = {}
    prereq_graph: dict[str, list[str]] = {}
    prev_end: float | None = None

    for idx, raw in enumerate(outline.topics):
        topic_id = f"topic-{idx + 1}"
        clean_title = raw.title.strip()
        if not clean_title:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="empty_topic_title",
                    message=f"Topic at index {idx} has an empty title.",
                )
            )

        start: float | None = None
        end: float | None = None
        if transcript.has_timestamps:
            if raw.start_seconds is None or raw.end_seconds is None:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="missing_timestamps",
                        message=f"Topic '{clean_title}' is missing start/end timestamps.",
                        topic_title=clean_title,
                    )
                )
            else:
                start = snap_timestamp_to_segments(raw.start_seconds, transcript.segments, "start")
                end = snap_timestamp_to_segments(raw.end_seconds, transcript.segments, "end")
                if prev_end is not None and start < prev_end:
                    overlap = prev_end - start
                    issues.append(
                        ValidationIssue(
                            severity="error" if overlap > 5.0 else "warning",
                            code="overlapping_topics",
                            message=(
                                f"Topic '{clean_title}' starts at {start:.1f}s before "
                                f"previous topic ended at {prev_end:.1f}s."
                            ),
                            topic_title=clean_title,
                        )
                    )
                    if overlap <= 5.0:
                        start = prev_end
                if end <= start:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="non_monotonic_topic",
                            message=(
                                f"Topic '{clean_title}' has end ({end:.1f}s) "
                                f"<= start ({start:.1f}s)."
                            ),
                            topic_title=clean_title,
                        )
                    )
                else:
                    if prev_end is not None and start - prev_end > coverage_tolerance_seconds:
                        issues.append(
                            ValidationIssue(
                                severity="warning",
                                code="coverage_gap",
                                message=(
                                    f"Gap of {start - prev_end:.1f}s before topic '{clean_title}'."
                                ),
                                topic_title=clean_title,
                            )
                        )
                    prev_end = end

        subtopics: list[ValidatedSubtopic] = []
        sub_prev_end: float | None = None
        for s_idx, raw_sub in enumerate(raw.subtopics):
            sub_start: float | None = None
            sub_end: float | None = None
            if (
                transcript.has_timestamps
                and raw_sub.start_seconds is not None
                and raw_sub.end_seconds is not None
            ):
                sub_start = snap_timestamp_to_segments(
                    raw_sub.start_seconds, transcript.segments, "start"
                )
                sub_end = snap_timestamp_to_segments(
                    raw_sub.end_seconds, transcript.segments, "end"
                )
                if start is not None:
                    sub_start = max(sub_start, start)
                if end is not None:
                    sub_end = min(sub_end, end)
                if sub_prev_end is not None and sub_start < sub_prev_end:
                    sub_start = sub_prev_end
                if sub_end <= sub_start:
                    continue
                sub_prev_end = sub_end
            subtopics.append(
                ValidatedSubtopic(
                    id=f"{topic_id}-sub-{s_idx + 1}",
                    title=raw_sub.title.strip() or f"Part {s_idx + 1}",
                    summary=raw_sub.summary.strip(),
                    start_seconds=sub_start,
                    end_seconds=sub_end,
                )
            )

        # Map prerequisite titles strictly to previously seen topics.
        prereq_ids: list[str] = []
        for prereq_title in raw.prerequisites:
            key = _normalize_text(prereq_title)
            ref_id = title_to_id.get(key)
            if ref_id is None:
                issues.append(
                    ValidationIssue(
                        severity="warning",
                        code="unresolved_prerequisite",
                        message=(
                            f"Prerequisite '{prereq_title}' for '{clean_title}' does not match "
                            "an earlier topic."
                        ),
                        topic_title=clean_title,
                    )
                )
                continue
            if ref_id not in prereq_ids:
                prereq_ids.append(ref_id)

        title_to_id[_normalize_text(clean_title)] = topic_id
        prereq_graph[topic_id] = prereq_ids
        validated_topics.append(
            ValidatedTopic(
                id=topic_id,
                title=clean_title,
                summary=raw.summary.strip(),
                order_index=idx,
                start_seconds=start,
                end_seconds=end,
                prerequisite_ids=prereq_ids,
                subtopics=subtopics,
            )
        )

    if _has_cycle(prereq_graph):
        issues.append(
            ValidationIssue(
                severity="error",
                code="prerequisite_cycle",
                message="Prerequisite graph contains a cycle.",
            )
        )

    if transcript.has_timestamps and effective_duration is not None and validated_topics:
        first_start = validated_topics[0].start_seconds
        last_end = validated_topics[-1].end_seconds
        if first_start is not None and first_start > coverage_tolerance_seconds:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="leading_uncovered_duration",
                    message=f"Outline starts at {first_start:.1f}s instead of near 0s.",
                )
            )
        if last_end is not None and effective_duration - last_end > coverage_tolerance_seconds:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="trailing_uncovered_duration",
                    message=(
                        f"Outline ends at {last_end:.1f}s, short of {effective_duration:.1f}s."
                    ),
                )
            )

    has_errors = any(i.severity == "error" for i in issues)
    return ValidationResult(
        is_valid=not has_errors,
        has_timestamps=transcript.has_timestamps,
        topics=validated_topics,
        issues=issues,
    )


def verify_quiz_question(
    question: QuizQuestionCandidate,
    transcript: TranscriptData,
    *,
    topic_start: float | None = None,
    topic_end: float | None = None,
    timestamp_tolerance_seconds: float = 15.0,
) -> VerifiedQuizQuestion:
    """Verify quiz evidence_quote and evidence_timestamp against transcript text."""
    issues: list[str] = []
    if question.correct_index >= len(question.options):
        issues.append(
            f"correct_index ({question.correct_index}) is out of range for "
            f"{len(question.options)} options."
        )

    norm_quote = _normalize_text(question.evidence_quote)
    norm_full = _normalize_text(transcript.full_text)
    quote_found = bool(norm_quote) and norm_quote in norm_full
    if not quote_found:
        issues.append("evidence_quote was not found verbatim in transcript.")

    resolved_ts = question.evidence_timestamp
    if transcript.has_timestamps:
        matched_seg_start: float | None = None
        if norm_quote:
            # Prefer exact single-segment match before falling back to a sliding window
            # so a quote inside segment N is not attributed to an earlier window start.
            for seg in transcript.segments:
                if norm_quote in _normalize_text(seg.text):
                    matched_seg_start = seg.start_seconds
                    break
            if matched_seg_start is None:
                for idx, seg in enumerate(transcript.segments):
                    window_end = min(idx + 6, len(transcript.segments))
                    window_text = " ".join(s.text for s in transcript.segments[idx:window_end])
                    if norm_quote in _normalize_text(window_text):
                        # Only attribute to `idx` if dropping `idx` loses the match.
                        tail_text = " ".join(
                            s.text for s in transcript.segments[idx + 1 : window_end]
                        )
                        if norm_quote not in _normalize_text(tail_text):
                            matched_seg_start = seg.start_seconds
                            break

        if resolved_ts is None:
            if matched_seg_start is not None:
                resolved_ts = matched_seg_start
            else:
                issues.append("evidence_timestamp is missing for timestamped transcript.")
        elif (
            matched_seg_start is not None
            and abs(resolved_ts - matched_seg_start) > timestamp_tolerance_seconds
        ):
            issues.append(
                f"evidence_timestamp ({resolved_ts:.1f}s) deviates from quote segment "
                f"({matched_seg_start:.1f}s)."
            )
            resolved_ts = matched_seg_start

        if resolved_ts is not None:
            if topic_start is not None and resolved_ts < topic_start - timestamp_tolerance_seconds:
                issues.append("evidence_timestamp falls before the lesson topic start.")
            if topic_end is not None and resolved_ts > topic_end + timestamp_tolerance_seconds:
                issues.append("evidence_timestamp falls after the lesson topic end.")
    else:
        resolved_ts = None

    return VerifiedQuizQuestion(
        question=question.question,
        options=question.options,
        correct_index=question.correct_index,
        explanation=question.explanation,
        evidence_quote=question.evidence_quote,
        evidence_timestamp=resolved_ts,
        verified=len(issues) == 0,
        verification_issues=issues,
    )
