"""Resumable native YouTube video-understanding pipeline powered by Gemini."""

from __future__ import annotations

import hashlib
import inspect
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, Field

from app.services.llm.provider import LLMResult, TokenUsage
from app.services.pipeline.prompts import SYSTEM_COURSE_ARCHITECT
from app.services.pipeline.types import (
    ChunkOutline,
    LessonNote,
    LessonQuiz,
    PipelineResult,
    PipelineStage,
    QuizDraft,
    ReconciledOutline,
    ValidatedSubtopic,
    ValidatedTopic,
    ValidationIssue,
    ValidationResult,
    VerifiedQuizQuestion,
)
from app.services.youtube.url_parser import VideoChapter

T = TypeVar("T", bound=BaseModel)

VIDEO_PROMPT_VERSION = "video-v1.1.0"
_NORM_RE = re.compile(r"[^a-z0-9\s]+")
_SPACE_RE = re.compile(r"\s+")


def _fmt_time(seconds: int | float) -> str:
    """Format seconds with clock time and integer seconds, e.g. '15:08 (908s)'."""
    total = max(0, round(float(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d} ({total}s)"
    return f"{minutes:02d}:{secs:02d} ({total}s)"

ProgressCallback = Callable[[str, int, dict[str, Any]], Awaitable[None] | None]


class VideoCapableLLM(Protocol):
    @property
    def model_name(self) -> str: ...

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]: ...

    async def generate_structured_from_video(
        self,
        schema: type[T],
        video_url: str,
        prompt: str,
        system: str | None = None,
        *,
        start_seconds: int | None = None,
        end_seconds: int | None = None,
        fps: float | None = None,
        max_tokens: int = 8192,
        temperature: float = 0.0,
    ) -> LLMResult[T]: ...


@dataclass(frozen=True, slots=True)
class VideoAnalysisInput:
    video_id: str
    video_url: str
    title: str
    duration_seconds: int
    description: str = ""
    chapters: list[VideoChapter] = field(default_factory=list)
    analysis_mode: str = "gemini_video"
    start_time_seconds: int = 0


@dataclass(frozen=True, slots=True)
class VideoWindow:
    index: int
    start_seconds: int
    end_seconds: int
    fps: float


class VideoAnalysisCheckpoint(BaseModel):
    cache_key: str
    video_id: str
    duration_seconds: int
    prompt_version: str
    model: str
    analysis_mode: str = "gemini_video"
    current_stage: PipelineStage = "segmenting"
    completed_stages: list[PipelineStage] = Field(default_factory=list)
    window_count: int = 0
    window_outlines: dict[int, ChunkOutline] = Field(default_factory=dict)
    reconciled_outline: ReconciledOutline | None = None
    validation: ValidationResult | None = None
    notes_by_topic: dict[str, LessonNote] = Field(default_factory=dict)
    quizzes_by_topic: dict[str, LessonQuiz] = Field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0


def build_video_cache_key(
    video_id: str,
    duration_seconds: int,
    model: str,
    prompt_version: str = VIDEO_PROMPT_VERSION,
    *,
    start_time_seconds: int = 0,
) -> str:
    """Deterministic cache key for native Gemini YouTube video analysis."""
    start_s = max(0, int(start_time_seconds))
    suffix = f"|start={start_s}" if start_s > 0 else ""
    payload = (
        f"video|{video_id.strip()}|{int(duration_seconds)}|{prompt_version.strip()}"
        f"|{model.strip()}{suffix}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_video_windows(
    duration_seconds: int,
    *,
    start_time_seconds: int = 0,
    single_window_limit_seconds: int = 1200,
    window_seconds: int = 1200,
    overlap_seconds: int = 60,
    short_fps: float = 0.5,
    long_fps: float = 0.25,
) -> list[VideoWindow]:
    """Partition remaining video range [start_time_seconds, duration_seconds] into windows."""
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive for video analysis.")
    start_s = int(start_time_seconds)
    if start_s < 0:
        raise ValueError("start_time_seconds cannot be negative.")
    if start_s >= duration_seconds:
        raise ValueError("start_time_seconds must be less than duration_seconds.")

    remaining = duration_seconds - start_s
    if remaining <= single_window_limit_seconds:
        return [
            VideoWindow(
                index=0,
                start_seconds=start_s,
                end_seconds=duration_seconds,
                fps=short_fps,
            )
        ]

    step = max(60, window_seconds - overlap_seconds)
    windows: list[VideoWindow] = []
    start = start_s
    while start < duration_seconds:
        end = min(duration_seconds, start + window_seconds)
        windows.append(
            VideoWindow(
                index=len(windows),
                start_seconds=start,
                end_seconds=end,
                fps=long_fps,
            )
        )
        if end >= duration_seconds:
            break
        start += step
    return windows


def _normalize_text(text: str) -> str:
    return _SPACE_RE.sub(" ", _NORM_RE.sub(" ", text.lower())).strip()


def _format_chapter_hints(chapters: list[VideoChapter], start_s: int, end_s: int) -> str:
    relevant = [c for c in chapters if start_s <= c.start_seconds < end_s]
    if not relevant:
        return ""
    lines = [f"- {_fmt_time(c.start_seconds)}: {c.title}" for c in relevant]
    return "\nCreator chapter hints (verify against actual video content):\n" + "\n".join(lines)


def _validate_video_outline(
    outline: ReconciledOutline,
    duration_seconds: int,
    *,
    start_time_seconds: int = 0,
) -> ValidationResult:
    """Deterministically clamp, sort, deduplicate, and validate topic timestamps."""
    issues: list[ValidationIssue] = []
    if not outline.topics:
        issues.append(
            ValidationIssue(
                severity="error",
                code="empty_outline",
                message="Video analysis returned no topics.",
            )
        )
        return ValidationResult(is_valid=False, has_timestamps=True, topics=[], issues=issues)

    # Sort by proposed start_seconds to keep lecture order monotonic.
    ordered_raw = sorted(
        outline.topics,
        key=lambda t: (float(t.start_seconds or 0.0), float(t.end_seconds or 0.0)),
    )
    range_start = float(max(0, start_time_seconds))
    total_dur = float(duration_seconds)
    remaining = max(0.0, total_dur - range_start)

    # Defensive guard: if Gemini returned clip-relative timestamps starting near 0
    # when a video start_offset was applied, shift them back to absolute YouTube time.
    if range_start > 0.0:
        proposed_starts = [float(t.start_seconds or 0.0) for t in ordered_raw]
        proposed_ends = [float(t.end_seconds or 0.0) for t in ordered_raw]
        if (
            proposed_starts
            and max(proposed_ends) <= remaining + 15.0
            and max(proposed_starts) < range_start
            and min(proposed_starts) <= 15.0
        ):
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="relative_timestamps_shifted",
                    message=(
                        f"Shifted clip-relative timestamps by +{range_start:.0f}s "
                        "to preserve original YouTube timestamps."
                    ),
                )
            )
            ordered_raw = [
                t.model_copy(
                    update={
                        "start_seconds": (
                            float(t.start_seconds) + range_start
                            if t.start_seconds is not None
                            else range_start
                        ),
                        "end_seconds": (
                            float(t.end_seconds) + range_start
                            if t.end_seconds is not None
                            else total_dur
                        ),
                        "subtopics": [
                            s.model_copy(
                                update={
                                    "start_seconds": (
                                        float(s.start_seconds) + range_start
                                        if s.start_seconds is not None
                                        else None
                                    ),
                                    "end_seconds": (
                                        float(s.end_seconds) + range_start
                                        if s.end_seconds is not None
                                        else None
                                    ),
                                }
                            )
                            for s in t.subtopics
                        ],
                    }
                )
                for t in ordered_raw
            ]

    validated: list[ValidatedTopic] = []
    title_to_id: dict[str, str] = {}
    prev_end = range_start

    for raw in ordered_raw:
        title = raw.title.strip()
        if not title:
            continue
        raw_start = float(raw.start_seconds if raw.start_seconds is not None else prev_end)
        raw_end = float(raw.end_seconds if raw.end_seconds is not None else total_dur)
        if raw_end <= range_start:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="skipped_watched_topic",
                    message=f"Excluded already-watched topic '{title}' ending at {raw_end:.1f}s.",
                    topic_title=title,
                )
            )
            continue
        start = max(range_start, min(total_dur, raw_start))
        end = max(range_start, min(total_dur, raw_end))
        if start < prev_end:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="overlapping_topics_clamped",
                    message=f"Clamped overlap on '{title}' from {start:.1f}s to {prev_end:.1f}s.",
                    topic_title=title,
                )
            )
            start = prev_end
        elif validated and start - prev_end > 30.0:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="coverage_gap",
                    message=(
                        f"Uncovered gap of {start - prev_end:.1f}s between "
                        f"'{validated[-1].title}' ({prev_end:.1f}s) and '{title}' ({start:.1f}s)."
                    ),
                    topic_title=title,
                )
            )
        if end <= start:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="dropped_zero_duration_topic",
                    message=f"Dropped topic '{title}' with non-positive duration after clamping.",
                    topic_title=title,
                )
            )
            continue

        topic_id = f"topic-{len(validated) + 1}"
        subs: list[ValidatedSubtopic] = []
        sub_prev = start
        for raw_sub in sorted(
            raw.subtopics,
            key=lambda s: float(s.start_seconds if s.start_seconds is not None else start),
        ):
            s_start = max(
                start,
                min(
                    end,
                    float(raw_sub.start_seconds if raw_sub.start_seconds is not None else sub_prev),
                ),
            )
            s_end = max(
                start,
                min(end, float(raw_sub.end_seconds if raw_sub.end_seconds is not None else end)),
            )
            if s_start < sub_prev:
                s_start = sub_prev
            if s_end <= s_start:
                continue
            subs.append(
                ValidatedSubtopic(
                    id=f"{topic_id}-sub-{len(subs) + 1}",
                    title=raw_sub.title.strip() or f"Part {len(subs) + 1}",
                    summary=raw_sub.summary.strip(),
                    start_seconds=round(s_start, 2),
                    end_seconds=round(s_end, 2),
                )
            )
            sub_prev = s_end

        prereq_ids: list[str] = []
        for prereq_title in raw.prerequisites:
            ref_id = title_to_id.get(_normalize_text(prereq_title))
            if ref_id and ref_id not in prereq_ids:
                prereq_ids.append(ref_id)

        title_to_id[_normalize_text(title)] = topic_id
        validated.append(
            ValidatedTopic(
                id=topic_id,
                title=title,
                summary=raw.summary.strip(),
                order_index=len(validated),
                start_seconds=round(start, 2),
                end_seconds=round(end, 2),
                prerequisite_ids=prereq_ids,
                subtopics=subs,
            )
        )
        prev_end = end

    if not validated:
        issues.append(
            ValidationIssue(
                severity="error",
                code="empty_outline_after_validation",
                message="No valid positive-duration topics remained after timestamp validation.",
            )
        )
        return ValidationResult(is_valid=False, has_timestamps=True, topics=[], issues=issues)

    # Extend minor boundary rounding gaps at start/end so the remaining duration is covered.
    if validated[0].start_seconds is not None and validated[0].start_seconds > range_start:
        if validated[0].start_seconds - range_start <= 15.0:
            validated[0] = validated[0].model_copy(update={"start_seconds": range_start})
        else:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="leading_uncovered_duration",
                    message=(
                        f"First topic starts at {validated[0].start_seconds:.1f}s "
                        f"(requested start {range_start:.1f}s)."
                    ),
                )
            )
    if validated[-1].end_seconds is not None and total_dur - validated[-1].end_seconds > 0.0:
        if total_dur - validated[-1].end_seconds <= 15.0:
            validated[-1] = validated[-1].model_copy(update={"end_seconds": total_dur})
        else:
            issues.append(
                ValidationIssue(
                    severity="warning",
                    code="trailing_uncovered_duration",
                    message=(
                        f"Last topic ends at {validated[-1].end_seconds:.1f}s of {total_dur:.1f}s."
                    ),
                )
            )

    has_errors = any(i.severity == "error" for i in issues)
    return ValidationResult(
        is_valid=not has_errors,
        has_timestamps=True,
        topics=validated,
        issues=issues,
    )


def _verify_video_quiz_question(
    question: Any,
    topic: ValidatedTopic,
    *,
    edge_tolerance_seconds: float = 5.0,
) -> VerifiedQuizQuestion:
    """Validate quiz answer bounds and evidence_timestamp strictly inside the topic."""
    issues: list[str] = []
    if question.correct_index >= len(question.options):
        issues.append(
            f"correct_index ({question.correct_index}) is out of range for "
            f"{len(question.options)} options."
        )
    if not (question.evidence_quote or "").strip():
        issues.append("evidence_quote is empty.")

    ts = question.evidence_timestamp
    if ts is None:
        issues.append("evidence_timestamp is missing for Gemini video analysis.")
    else:
        lo = (topic.start_seconds or 0.0) - edge_tolerance_seconds
        hi = (topic.end_seconds or float("inf")) + edge_tolerance_seconds
        if ts < lo or ts > hi:
            issues.append(
                f"evidence_timestamp ({ts:.1f}s) falls outside topic range "
                f"[{topic.start_seconds:.1f}s, {topic.end_seconds:.1f}s]."
            )

    return VerifiedQuizQuestion(
        question=question.question,
        options=question.options,
        correct_index=question.correct_index,
        explanation=question.explanation,
        evidence_quote=question.evidence_quote,
        evidence_timestamp=ts,
        verified=len(issues) == 0,
        verification_issues=issues,
    )


def _sanitize_note_timestamps(
    note: LessonNote,
    topic: ValidatedTopic,
    *,
    edge_tolerance_seconds: float = 5.0,
) -> LessonNote:
    """Null out key_term timestamps that fall outside the topic range instead of faking them."""
    lo = (topic.start_seconds or 0.0) - edge_tolerance_seconds
    hi = (topic.end_seconds or float("inf")) + edge_tolerance_seconds
    cleaned_terms = []
    for term in note.key_terms:
        ts = term.timestamp_seconds
        if ts is not None and (ts < lo or ts > hi):
            cleaned_terms.append(term.model_copy(update={"timestamp_seconds": None}))
        else:
            cleaned_terms.append(term)
    return note.model_copy(update={"key_terms": cleaned_terms})


def _build_window_outline_prompt(
    item: VideoAnalysisInput,
    win: VideoWindow,
    *,
    previous_topics: list[str] | None = None,
) -> str:
    hints = _format_chapter_hints(item.chapters, win.start_seconds, win.end_seconds)
    start_note = ""
    if item.start_time_seconds > 0 and win.start_seconds == item.start_time_seconds:
        start_note = (
            f"\nIMPORTANT: The learner has ALREADY watched 00:00 (0s) to "
            f"{_fmt_time(item.start_time_seconds)}. "
            "Do NOT create lessons for already-watched content before "
            f"{_fmt_time(item.start_time_seconds)}. "
            f"The FIRST topic MUST start at {_fmt_time(item.start_time_seconds)} so no remaining "
            "unwatched content is skipped.\n"
        )
    continuity_note = ""
    if previous_topics:
        prev_list = ", ".join(previous_topics[-2:])
        continuity_note = (
            f"\nPrevious window ended with: {prev_list}. Continue from there without dropping "
            "distinct concepts or collapsing multiple sections into one topic.\n"
        )
    return (
        f"Lecture title: {item.title}\n"
        f"Total video duration: {_fmt_time(item.duration_seconds)}.\n"
        f"Watch this video clip from {_fmt_time(win.start_seconds)} to "
        f"{_fmt_time(win.end_seconds)} (window {win.index + 1}).\n"
        f"NOTE ON TIMESTAMPS: This clip starts at original YouTube time "
        f"{_fmt_time(win.start_seconds)}. Report ALL start_seconds and end_seconds as TRUE "
        f"TOTAL SECONDS in [{win.start_seconds}, {win.end_seconds}]. "
        "NEVER concatenate MM:SS digits as an integer "
        "(for example, 17:40 is 1060 seconds = 17*60+40, NOT 1740).\n"
        f"{start_note}{continuity_note}\n"
        "Analyze the ACTUAL spoken explanations, visuals, slides, code, and formulas.\n"
        "Extract coherent logical topics and nested subtopics (DO NOT split into arbitrary "
        "fixed-time blocks, and DO NOT collapse 10+ minutes of distinct sections or worked "
        "problems into a single catch-all topic). Cover the ENTIRE window with no multi-minute "
        "gaps.\n"
        "Include topic prerequisites ONLY when a topic genuinely requires an earlier concept."
        f"{hints}"
    )


def _build_video_reconcile_prompt(
    item: VideoAnalysisInput,
    window_outlines: list[ChunkOutline],
) -> str:
    serialized = json.dumps([w.model_dump() for w in window_outlines], ensure_ascii=False)
    range_start = max(0, item.start_time_seconds)
    hints = _format_chapter_hints(item.chapters, range_start, item.duration_seconds)
    return (
        f"Lecture title: {item.title}\n"
        f"Total duration: {_fmt_time(item.duration_seconds)}.\n"
        "Merge these overlapping window outlines into ONE clean, non-overlapping, monotonically "
        f"ordered course outline covering {_fmt_time(range_start)} to "
        f"{_fmt_time(item.duration_seconds)} with NO multi-minute gaps.\n"
        f"Exclude any already-watched content before {_fmt_time(range_start)}. "
        "Merge ONLY topics that genuinely span across window boundaries; preserve distinct "
        "concepts, numbered examples/patterns, and creator chapters. Do NOT drop middle segments "
        "or collapse multiple topics into one vague umbrella topic.\n"
        "Keep prerequisite references matching exact earlier topic titles whenever a topic "
        "builds on an earlier concept. Report all timestamps as TRUE TOTAL SECONDS "
        "(minutes*60 + seconds, NEVER concatenated MMSS digits)."
        f"{hints}\n\n"
        f"WINDOW OUTLINES JSON:\n{serialized}"
    )


def _build_video_notes_prompt(item: VideoAnalysisInput, topic: ValidatedTopic) -> str:
    t_start = topic.start_seconds or 0.0
    t_end = topic.end_seconds or float(item.duration_seconds)
    return (
        f"Course: {item.title}\n"
        f"Lesson topic: {topic.title}\n"
        f"Clip time range: {_fmt_time(t_start)} to {_fmt_time(t_end)}\n"
        f"Summary hint: {topic.summary}\n\n"
        f"TIMESTAMP RULE: This clip starts at 00:00 which corresponds to original YouTube time "
        f"{_fmt_time(t_start)}. Convert every timestamp to TRUE TOTAL SECONDS "
        f"(minutes*60 + seconds) strictly inside [{round(t_start)}, {round(t_end)}]. "
        "If referencing clip time offset t, add "
        f"{round(t_start)}. NEVER write MM:SS digits as an integer "
        "(e.g. 11:49 is 709 seconds, NOT 1149).\n\n"
        "Watch this lesson segment carefully. Produce structured study notes grounded ONLY in "
        "what is actually shown or spoken:\n"
        "- summary: crisp overview of what the instructor teaches.\n"
        "- key_points: concrete takeaways, instructor examples, and step-by-step reasoning.\n"
        "- key_terms: definitions, formulas, and technical concepts with TRUE TOTAL "
        "timestamp_seconds strictly inside this lesson segment.\n"
        "- recap: brief 2-sentence review prompt."
    )


def _build_video_quiz_prompt(
    item: VideoAnalysisInput,
    topic: ValidatedTopic,
    question_count: int,
) -> str:
    t_start = topic.start_seconds or 0.0
    t_end = topic.end_seconds or float(item.duration_seconds)
    return (
        f"Course: {item.title}\n"
        f"Lesson topic: {topic.title}\n"
        f"Clip time range: {_fmt_time(t_start)} to {_fmt_time(t_end)}\n\n"
        f"TIMESTAMP RULE: This clip starts at 00:00 which corresponds to original YouTube time "
        f"{_fmt_time(t_start)}. Convert every `evidence_timestamp` to TRUE TOTAL SECONDS "
        f"(minutes*60 + seconds) strictly inside [{round(t_start)}, {round(t_end)}]. "
        "If referencing clip time offset t, add "
        f"{round(t_start)}. NEVER write MM:SS digits as an integer "
        "(e.g. 17:40 is 1060 seconds, NOT 1740).\n\n"
        f"Create {question_count} multiple-choice comprehension questions grounded in THIS "
        "video segment (analysis_mode=gemini_video).\n"
        "PEDAGOGY RULES:\n"
        "- Test conceptual understanding, reasoning, mechanisms, formulas, and worked examples.\n"
        "- DO NOT ask trivia about the channel name, course title/sheet, Patreon, sponsors, "
        "funding firms, acknowledgments, or video metadata.\n"
        "Each question MUST include:\n"
        "- 4 clear options and correct_index (0-based)\n"
        "- concise explanation\n"
        "- evidence_quote: short faithful quote/paraphrase of what the instructor said or showed\n"
        "- evidence_timestamp: TRUE TOTAL SECONDS strictly between "
        f"{round(t_start)} and {round(t_end)}."
    )


class VideoAnalysisRunner:
    """Resumable multi-stage Gemini native YouTube video analyzer."""

    def __init__(
        self,
        llm: VideoCapableLLM,
        *,
        prompt_version: str = VIDEO_PROMPT_VERSION,
        window_seconds: int = 1200,
        overlap_seconds: int = 60,
        short_fps: float = 0.5,
        long_fps: float = 0.25,
        quiz_questions_per_topic: int = 4,
        on_stage_progress: ProgressCallback | None = None,
    ) -> None:
        self._llm = llm
        self._prompt_version = prompt_version
        self._window_seconds = window_seconds
        self._overlap_seconds = overlap_seconds
        self._short_fps = short_fps
        self._long_fps = long_fps
        self._quiz_questions_per_topic = quiz_questions_per_topic
        self._on_stage_progress = on_stage_progress

    async def _emit(self, stage: str, pct: int, cp: VideoAnalysisCheckpoint) -> None:
        if self._on_stage_progress is None:
            return
        res = self._on_stage_progress(stage, pct, cp.model_dump(mode="json"))
        if inspect.isawaitable(res):
            await res

    def _add_usage(self, cp: VideoAnalysisCheckpoint, usage: TokenUsage) -> None:
        cp.input_tokens += usage.input_tokens
        cp.output_tokens += usage.output_tokens

    def _mark_done(self, cp: VideoAnalysisCheckpoint, stage: PipelineStage) -> None:
        if stage not in cp.completed_stages:
            cp.completed_stages.append(stage)

    async def run(
        self,
        video: VideoAnalysisInput,
        *,
        checkpoint: dict[str, Any] | VideoAnalysisCheckpoint | None = None,
    ) -> PipelineResult:
        start_offset = max(0, int(video.start_time_seconds))
        cache_key = build_video_cache_key(
            video.video_id,
            video.duration_seconds,
            self._llm.model_name,
            self._prompt_version,
            start_time_seconds=start_offset,
        )
        cp: VideoAnalysisCheckpoint
        if isinstance(checkpoint, VideoAnalysisCheckpoint) and checkpoint.cache_key == cache_key:
            cp = checkpoint.model_copy(deep=True)
        elif isinstance(checkpoint, dict) and checkpoint.get("cache_key") == cache_key:
            cp = VideoAnalysisCheckpoint.model_validate(checkpoint)
        else:
            cp = VideoAnalysisCheckpoint(
                cache_key=cache_key,
                video_id=video.video_id,
                duration_seconds=video.duration_seconds,
                prompt_version=self._prompt_version,
                model=self._llm.model_name,
                analysis_mode=video.analysis_mode,
            )

        windows = build_video_windows(
            video.duration_seconds,
            start_time_seconds=start_offset,
            single_window_limit_seconds=self._window_seconds,
            window_seconds=self._window_seconds,
            overlap_seconds=self._overlap_seconds,
            short_fps=self._short_fps,
            long_fps=self._long_fps,
        )
        cp.window_count = len(windows)
        if "segmenting" not in cp.completed_stages:
            cp.current_stage = "segmenting"
            self._mark_done(cp, "segmenting")
            await self._emit("segmenting", 10, cp)

        if "outlining" not in cp.completed_stages:
            cp.current_stage = "outlining"
            for win in windows:
                if win.index in cp.window_outlines:
                    continue
                prev_titles: list[str] | None = None
                if win.index > 0 and (win.index - 1) in cp.window_outlines:
                    prev_titles = [t.title for t in cp.window_outlines[win.index - 1].topics]
                outline_res = await self._llm.generate_structured_from_video(
                    ChunkOutline,
                    video.video_url,
                    _build_window_outline_prompt(video, win, previous_topics=prev_titles),
                    system=SYSTEM_COURSE_ARCHITECT,
                    start_seconds=win.start_seconds,
                    end_seconds=win.end_seconds,
                    fps=win.fps,
                    max_tokens=8192,
                )
                self._add_usage(cp, outline_res.usage)
                cp.window_outlines[win.index] = outline_res.value.model_copy(
                    update={"chunk_index": win.index}
                )
                pct = 10 + round(35 * (len(cp.window_outlines) / max(1, len(windows))))
                await self._emit("outlining", pct, cp)
            self._mark_done(cp, "outlining")

        if "reconciling" not in cp.completed_stages or cp.reconciled_outline is None:
            cp.current_stage = "reconciling"
            ordered = [cp.window_outlines[i] for i in sorted(cp.window_outlines)]
            if len(ordered) == 1:
                cp.reconciled_outline = ReconciledOutline(
                    course_summary=video.title,
                    topics=ordered[0].topics,
                )
            else:
                rec_res = await self._llm.generate_structured(
                    ReconciledOutline,
                    _build_video_reconcile_prompt(video, ordered),
                    system=SYSTEM_COURSE_ARCHITECT,
                    max_tokens=8192,
                )
                self._add_usage(cp, rec_res.usage)
                cp.reconciled_outline = rec_res.value
            self._mark_done(cp, "reconciling")
            await self._emit("reconciling", 55, cp)

        if "validating" not in cp.completed_stages or cp.validation is None:
            cp.current_stage = "validating"
            cp.validation = _validate_video_outline(
                cp.reconciled_outline,
                video.duration_seconds,
                start_time_seconds=start_offset,
            )
            self._mark_done(cp, "validating")
            await self._emit("validating", 65, cp)

        topics = cp.validation.topics
        if "generating_notes" not in cp.completed_stages:
            cp.current_stage = "generating_notes"
            for topic in topics:
                if topic.id in cp.notes_by_topic:
                    continue
                t_start = max(start_offset, int(topic.start_seconds or start_offset))
                t_end = int(topic.end_seconds or video.duration_seconds)
                fps = self._short_fps if (t_end - t_start) <= 1200 else self._long_fps
                note_res = await self._llm.generate_structured_from_video(
                    LessonNote,
                    video.video_url,
                    _build_video_notes_prompt(video, topic),
                    system=SYSTEM_COURSE_ARCHITECT,
                    start_seconds=t_start,
                    end_seconds=max(t_start + 1, t_end),
                    fps=fps,
                    max_tokens=4096,
                )
                self._add_usage(cp, note_res.usage)
                cleaned_note = _sanitize_note_timestamps(
                    note_res.value.model_copy(update={"topic_id": topic.id}),
                    topic,
                )
                cp.notes_by_topic[topic.id] = cleaned_note
                pct = 65 + round(20 * (len(cp.notes_by_topic) / max(1, len(topics))))
                await self._emit("generating_notes", pct, cp)
            self._mark_done(cp, "generating_notes")

        if "generating_quizzes" not in cp.completed_stages:
            cp.current_stage = "generating_quizzes"
            for topic in topics:
                if topic.id in cp.quizzes_by_topic:
                    continue
                t_start = max(start_offset, int(topic.start_seconds or start_offset))
                t_end = int(topic.end_seconds or video.duration_seconds)
                fps = self._short_fps if (t_end - t_start) <= 1200 else self._long_fps
                quiz_res = await self._llm.generate_structured_from_video(
                    QuizDraft,
                    video.video_url,
                    _build_video_quiz_prompt(video, topic, self._quiz_questions_per_topic),
                    system=SYSTEM_COURSE_ARCHITECT,
                    start_seconds=t_start,
                    end_seconds=max(t_start + 1, t_end),
                    fps=fps,
                    max_tokens=4096,
                )
                self._add_usage(cp, quiz_res.usage)
                verified = [_verify_video_quiz_question(q, topic) for q in quiz_res.value.questions]
                cp.quizzes_by_topic[topic.id] = LessonQuiz(topic_id=topic.id, questions=verified)
                pct = 85 + round(15 * (len(cp.quizzes_by_topic) / max(1, len(topics))))
                await self._emit("generating_quizzes", pct, cp)
            self._mark_done(cp, "generating_quizzes")
            cp.current_stage = "completed"
            self._mark_done(cp, "completed")
            await self._emit("completed", 100, cp)

        ordered_notes = [cp.notes_by_topic[t.id] for t in topics if t.id in cp.notes_by_topic]
        ordered_quizzes = [cp.quizzes_by_topic[t.id] for t in topics if t.id in cp.quizzes_by_topic]
        return PipelineResult(
            cache_key=cp.cache_key,
            prompt_version=cp.prompt_version,
            model=cp.model,
            outline=cp.reconciled_outline,
            validation=cp.validation,
            notes=ordered_notes,
            quizzes=ordered_quizzes,
            stages_completed=cp.completed_stages,
            input_tokens=cp.input_tokens,
            output_tokens=cp.output_tokens,
            analysis_mode=video.analysis_mode,
        )
