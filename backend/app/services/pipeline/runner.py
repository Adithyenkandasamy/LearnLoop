"""Resumable multi-pass course generation pipeline orchestrator."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable

from app.services.llm.provider import LLMProvider, TokenUsage
from app.services.pipeline.chunker import chunk_transcript, format_segment_line
from app.services.pipeline.prompts import (
    PROMPT_VERSION,
    SYSTEM_COURSE_ARCHITECT,
    build_notes_prompt,
    build_outline_prompt,
    build_quiz_prompt,
    build_reconcile_prompt,
    build_repair_prompt,
    compute_cache_key,
)
from app.services.pipeline.types import (
    ChunkOutline,
    LessonNote,
    LessonQuiz,
    PipelineCheckpoint,
    PipelineResult,
    QuizDraft,
    ReconciledOutline,
    ValidatedTopic,
)
from app.services.pipeline.validator import validate_and_snap_outline, verify_quiz_question
from app.services.transcripts.provider import TranscriptData
from app.services.youtube.url_parser import VideoChapter

StageCallback = Callable[[PipelineCheckpoint], Awaitable[None] | None]


def _slice_topic_transcript(
    transcript: TranscriptData,
    topic: ValidatedTopic,
    *,
    max_chars: int = 24_000,
) -> str:
    if not transcript.has_timestamps or topic.start_seconds is None or topic.end_seconds is None:
        return transcript.full_text[:max_chars]
    selected = [
        format_segment_line(seg, has_timestamps=True)
        for seg in transcript.segments
        if seg.start_seconds is not None
        and (seg.end_seconds or seg.start_seconds) >= topic.start_seconds
        and seg.start_seconds <= topic.end_seconds
    ]
    joined = "\n".join(selected)
    return joined[:max_chars] if joined else transcript.full_text[:max_chars]


class PipelineRunner:
    """Orchestrates segmenting -> outlining -> reconciling -> validating -> notes -> quizzes."""

    def __init__(
        self,
        llm: LLMProvider,
        *,
        prompt_version: str = PROMPT_VERSION,
        target_chunk_tokens: int = 13_500,
        max_chunk_tokens: int = 15_000,
        overlap_ratio: float = 0.08,
        max_repair_retries: int = 1,
        quiz_questions_per_topic: int = 3,
        on_stage_complete: StageCallback | None = None,
    ) -> None:
        self._llm = llm
        self._prompt_version = prompt_version
        self._target_chunk_tokens = target_chunk_tokens
        self._max_chunk_tokens = max_chunk_tokens
        self._overlap_ratio = overlap_ratio
        self._max_repair_retries = max_repair_retries
        self._quiz_questions_per_topic = quiz_questions_per_topic
        self._on_stage_complete = on_stage_complete

    async def _emit(self, cp: PipelineCheckpoint) -> None:
        if self._on_stage_complete is None:
            return
        res = self._on_stage_complete(cp)
        if inspect.isawaitable(res):
            await res

    def _add_usage(self, cp: PipelineCheckpoint, usage: TokenUsage) -> None:
        cp.input_tokens += usage.input_tokens
        cp.output_tokens += usage.output_tokens

    def _mark_done(self, cp: PipelineCheckpoint, stage: str) -> None:
        if stage not in cp.completed_stages:
            cp.completed_stages.append(stage)  # type: ignore[arg-type]

    async def run(
        self,
        video_id: str,
        title: str,
        transcript: TranscriptData,
        *,
        video_duration_seconds: float | None = None,
        chapters: list[VideoChapter] | None = None,
        checkpoint: PipelineCheckpoint | None = None,
    ) -> PipelineResult:
        cache_key = compute_cache_key(
            video_id=video_id,
            transcript_hash=transcript.transcript_hash,
            prompt_version=self._prompt_version,
            model=self._llm.model_name,
        )
        if checkpoint is not None and checkpoint.cache_key == cache_key:
            cp = checkpoint.model_copy(deep=True)
        else:
            cp = PipelineCheckpoint(
                cache_key=cache_key,
                video_id=video_id,
                transcript_hash=transcript.transcript_hash,
                prompt_version=self._prompt_version,
                model=self._llm.model_name,
            )

        # Stage 1: segmenting
        chunks = chunk_transcript(
            transcript,
            target_tokens=self._target_chunk_tokens,
            max_tokens=self._max_chunk_tokens,
            overlap_ratio=self._overlap_ratio,
        )
        cp.chunk_count = len(chunks)
        if "segmenting" not in cp.completed_stages:
            cp.current_stage = "segmenting"
            self._mark_done(cp, "segmenting")
            await self._emit(cp)

        # Stage 2: outlining
        if "outlining" not in cp.completed_stages:
            cp.current_stage = "outlining"
            for chunk in chunks:
                if chunk.index in cp.chunk_outlines:
                    continue
                outline_res = await self._llm.generate_structured(
                    ChunkOutline,
                    build_outline_prompt(
                        title=title,
                        chunk_index=chunk.index,
                        total_chunks=len(chunks),
                        chunk_text=chunk.text,
                        has_timestamps=transcript.has_timestamps,
                    ),
                    system=SYSTEM_COURSE_ARCHITECT,
                    max_tokens=8192,
                )
                self._add_usage(cp, outline_res.usage)
                cp.chunk_outlines[chunk.index] = outline_res.value.model_copy(
                    update={"chunk_index": chunk.index}
                )
            self._mark_done(cp, "outlining")
            await self._emit(cp)

        # Stage 3: reconciling
        if "reconciling" not in cp.completed_stages or cp.reconciled_outline is None:
            cp.current_stage = "reconciling"
            ordered_outlines = [cp.chunk_outlines[i] for i in sorted(cp.chunk_outlines)]
            tx_start_s = 0.0
            if transcript.has_timestamps and transcript.segments:
                first_ts = next(
                    (s.start_seconds for s in transcript.segments if s.start_seconds is not None),
                    0.0,
                )
                tx_start_s = float(first_ts or 0.0)
            relevant_chapters = (
                [c for c in chapters if c.start_seconds >= tx_start_s - 60.0]
                if chapters and tx_start_s > 60.0
                else chapters
            )
            reconcile_res = await self._llm.generate_structured(
                ReconciledOutline,
                build_reconcile_prompt(
                    title=title,
                    chunk_outlines=ordered_outlines,
                    has_timestamps=transcript.has_timestamps,
                    video_duration_seconds=video_duration_seconds or transcript.duration_seconds,
                    chapters=relevant_chapters,
                ),
                system=SYSTEM_COURSE_ARCHITECT,
                max_tokens=16384,
            )
            self._add_usage(cp, reconcile_res.usage)
            cp.reconciled_outline = reconcile_res.value
            self._mark_done(cp, "reconciling")
            await self._emit(cp)

        # Stage 4: validating (+ targeted repair retry)
        assert cp.reconciled_outline is not None
        if "validating" not in cp.completed_stages or cp.validation is None:
            cp.current_stage = "validating"
            validation = validate_and_snap_outline(
                cp.reconciled_outline,
                transcript,
                video_duration_seconds=video_duration_seconds,
            )
            while not validation.is_valid and cp.repair_attempts < self._max_repair_retries:
                cp.repair_attempts += 1
                repaired = await self._llm.generate_structured(
                    ReconciledOutline,
                    build_repair_prompt(
                        title=title,
                        outline=cp.reconciled_outline,
                        issues=validation.errors,
                        video_duration_seconds=video_duration_seconds
                        or transcript.duration_seconds,
                    ),
                    system=SYSTEM_COURSE_ARCHITECT,
                    max_tokens=16384,
                )
                self._add_usage(cp, repaired.usage)
                cp.reconciled_outline = repaired.value
                validation = validate_and_snap_outline(
                    cp.reconciled_outline,
                    transcript,
                    video_duration_seconds=video_duration_seconds,
                )
            cp.validation = validation
            self._mark_done(cp, "validating")
            await self._emit(cp)

        # Stage 5: generating_notes
        if "generating_notes" not in cp.completed_stages:
            cp.current_stage = "generating_notes"
            for topic in cp.validation.topics:
                if topic.id in cp.notes_by_topic:
                    continue
                topic_slice = _slice_topic_transcript(transcript, topic)
                note_res = await self._llm.generate_structured(
                    LessonNote,
                    build_notes_prompt(
                        title=title,
                        topic=topic,
                        transcript_slice=topic_slice,
                        has_timestamps=transcript.has_timestamps,
                    ),
                    system=SYSTEM_COURSE_ARCHITECT,
                )
                self._add_usage(cp, note_res.usage)
                cp.notes_by_topic[topic.id] = note_res.value.model_copy(
                    update={"topic_id": topic.id}
                )
                await self._emit(cp)
            self._mark_done(cp, "generating_notes")
            await self._emit(cp)

        # Stage 6: generating_quizzes
        if "generating_quizzes" not in cp.completed_stages:
            cp.current_stage = "generating_quizzes"
            for topic in cp.validation.topics:
                if topic.id in cp.quizzes_by_topic:
                    continue
                topic_slice = _slice_topic_transcript(transcript, topic)
                quiz_res = await self._llm.generate_structured(
                    QuizDraft,
                    build_quiz_prompt(
                        title=title,
                        topic=topic,
                        transcript_slice=topic_slice,
                        has_timestamps=transcript.has_timestamps,
                        question_count=self._quiz_questions_per_topic,
                    ),
                    system=SYSTEM_COURSE_ARCHITECT,
                )
                self._add_usage(cp, quiz_res.usage)
                verified = [
                    verify_quiz_question(
                        q,
                        transcript,
                        topic_start=topic.start_seconds,
                        topic_end=topic.end_seconds,
                    )
                    for q in quiz_res.value.questions
                ]
                cp.quizzes_by_topic[topic.id] = LessonQuiz(
                    topic_id=topic.id,
                    questions=verified,
                )
                await self._emit(cp)
            self._mark_done(cp, "generating_quizzes")
            cp.current_stage = "completed"
            self._mark_done(cp, "completed")
            await self._emit(cp)

        ordered_notes = [
            cp.notes_by_topic[t.id] for t in cp.validation.topics if t.id in cp.notes_by_topic
        ]
        ordered_quizzes = [
            cp.quizzes_by_topic[t.id] for t in cp.validation.topics if t.id in cp.quizzes_by_topic
        ]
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
        )
