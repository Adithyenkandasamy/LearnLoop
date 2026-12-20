"""Integration tests for Gemini native YouTube video analysis (`VideoAnalysisRunner`)."""

from __future__ import annotations

import os
from typing import Any, TypeVar

import pytest
from app.services.llm.provider import LLMResult, TokenUsage
from app.services.pipeline import (
    ChunkOutline,
    LessonNote,
    RawSubtopic,
    RawTopic,
    ReconciledOutline,
    VideoAnalysisInput,
    VideoAnalysisRunner,
    build_video_cache_key,
    build_video_windows,
)
from app.services.pipeline.types import QuizDraft, QuizQuestionCandidate
from app.services.youtube import VideoChapter
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class _StubVideoLLM:
    def __init__(self, *, fail_on_window: int | None = None) -> None:
        self.video_calls: list[tuple[str, int | None, int | None, float | None]] = []
        self.text_calls: list[str] = []
        self._fail_on_window = fail_on_window
        self._failed_once = False

    @property
    def model_name(self) -> str:
        return "gemini-3.5-flash-lite"

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        self.text_calls.append(schema.__name__)
        if schema is ReconciledOutline:
            out = ReconciledOutline(
                course_summary="2-hour distributed systems lecture",
                topics=[
                    RawTopic(
                        title="Foundations",
                        summary="Models and clocks",
                        start_seconds=0.0,
                        end_seconds=1800.0,
                        subtopics=[
                            RawSubtopic(title="Clocks", start_seconds=0.0, end_seconds=900.0)
                        ],
                    ),
                    RawTopic(
                        title="Consensus",
                        summary="Raft overview",
                        start_seconds=1750.0,  # intentional slight overlap to test clamping
                        end_seconds=7200.0,
                        prerequisites=["Foundations"],
                        subtopics=[
                            RawSubtopic(
                                title="Leader Election", start_seconds=1800.0, end_seconds=3600.0
                            ),
                            RawSubtopic(
                                title="Log Replication", start_seconds=3600.0, end_seconds=7200.0
                            ),
                        ],
                    ),
                ],
            )
            return LLMResult(value=out, model=self.model_name, usage=TokenUsage(200, 100))  # type: ignore[return-value]
        raise AssertionError(f"Unexpected schema {schema}")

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
    ) -> LLMResult[T]:
        idx = len(self.video_calls)
        self.video_calls.append((schema.__name__, start_seconds, end_seconds, fps))
        if (
            schema is ChunkOutline
            and self._fail_on_window is not None
            and idx == self._fail_on_window
            and not self._failed_once
        ):
            self._failed_once = True
            raise RuntimeError("transient failure on window")

        usage = TokenUsage(input_tokens=1000, output_tokens=200)
        if schema is ChunkOutline:
            s = float(start_seconds or 0)
            e = float(end_seconds or 600)
            out = ChunkOutline(
                topics=[
                    RawTopic(
                        title=f"Topic {s:.0f}-{e:.0f}",
                        summary="Covered in window.",
                        start_seconds=s,
                        end_seconds=e,
                        subtopics=[RawSubtopic(title="Core idea", start_seconds=s, end_seconds=e)],
                    )
                ]
            )
            return LLMResult(value=out, model=self.model_name, usage=usage)  # type: ignore[return-value]
        if schema is LessonNote:
            note = LessonNote(
                title="Notes",
                summary="Summary from video.",
                key_points=["Key example shown at board."],
            )
            return LLMResult(value=note, model=self.model_name, usage=usage)  # type: ignore[return-value]
        if schema is QuizDraft:
            s = float(start_seconds or 0)
            e = float(end_seconds or 600)
            draft = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="In-bounds question?",
                        options=["A", "B", "C", "D"],
                        correct_index=0,
                        explanation="Shown during segment.",
                        evidence_quote="Instructor writes equation on slide.",
                        evidence_timestamp=min(e, s + 30.0),
                    ),
                    QuizQuestionCandidate(
                        question="Out-of-bounds question?",
                        options=["A", "B", "C", "D"],
                        correct_index=1,
                        explanation="Bad timestamp.",
                        evidence_quote="Outside segment.",
                        evidence_timestamp=e + 120.0,
                    ),
                ]
            )
            return LLMResult(value=draft, model=self.model_name, usage=usage)  # type: ignore[return-value]
        raise AssertionError(f"Unexpected schema {schema}")


def test_build_video_windows_short_and_long() -> None:
    short = build_video_windows(900)
    assert len(short) == 1
    assert short[0].start_seconds == 0
    assert short[0].end_seconds == 900
    assert short[0].fps == 0.5

    long_wins = build_video_windows(7200)
    assert len(long_wins) == 7
    assert long_wins[0].start_seconds == 0
    assert long_wins[-1].end_seconds == 7200
    assert all(w.fps == 0.25 for w in long_wins)
    assert long_wins[1].start_seconds < long_wins[0].end_seconds  # overlap preserved


@pytest.mark.asyncio
async def test_video_runner_short_video_and_quiz_bounds_validation() -> None:
    video = VideoAnalysisInput(
        video_id="short123456",
        video_url="https://www.youtube.com/watch?v=short123456",
        title="Intro to Backprop",
        duration_seconds=600,
        chapters=[VideoChapter(0, "Intro", 0, 300), VideoChapter(1, "Chain rule", 300, 600)],
    )
    llm = _StubVideoLLM()
    stages: list[tuple[str, int]] = []

    def on_progress(stage: str, pct: int, _cp: dict[str, Any]) -> None:
        stages.append((stage, pct))

    result = await VideoAnalysisRunner(llm, on_stage_progress=on_progress).run(video)
    assert result.analysis_mode == "gemini_video"
    assert result.cache_key == build_video_cache_key("short123456", 600, "gemini-3.5-flash-lite")
    assert result.validation.is_valid is True
    assert llm.text_calls == []  # single window skips redundant reconcile LLM call
    assert result.notes
    assert len(result.quizzes) == 1
    assert result.quizzes[0].questions[0].verified is True
    assert result.quizzes[0].questions[1].verified is False
    assert stages[-1] == ("completed", 100)


@pytest.mark.asyncio
async def test_video_runner_long_video_checkpoint_resume_and_clamping() -> None:
    video = VideoAnalysisInput(
        video_id="long1234567",
        video_url="https://www.youtube.com/watch?v=long1234567",
        title="Distributed Systems",
        duration_seconds=7200,
    )
    saved_cp: dict[str, Any] | None = None

    def capture(_stage: str, _pct: int, cp: dict[str, Any]) -> None:
        nonlocal saved_cp
        saved_cp = cp

    llm1 = _StubVideoLLM(fail_on_window=2)
    with pytest.raises(RuntimeError, match="transient failure"):
        await VideoAnalysisRunner(llm1, on_stage_progress=capture).run(video)

    assert saved_cp is not None
    assert len(saved_cp["window_outlines"]) == 2  # windows 0 and 1 persisted

    llm2 = _StubVideoLLM()
    result = await VideoAnalysisRunner(llm2, on_stage_progress=capture).run(
        video, checkpoint=saved_cp
    )
    # Resumed at window 2 -> only 5 remaining outline calls (not 7)!
    outline_calls = [c for c in llm2.video_calls if c[0] == "ChunkOutline"]
    assert len(outline_calls) == 5
    assert llm2.text_calls == ["ReconciledOutline"]
    assert result.validation.is_valid is True
    # Slight overlap (1750 vs 1800) clamped cleanly & prereq preserved.
    topics = result.validation.topics
    assert topics[0].end_seconds == 1800.0
    assert topics[1].start_seconds == 1800.0
    assert topics[1].prerequisite_ids == ["topic-1"]


@pytest.mark.skipif(
    not os.environ.get("RUN_LIVE_GEMINI_VIDEO"),
    reason="Set RUN_LIVE_GEMINI_VIDEO=1 to run live Gemini YouTube video analysis.",
)
@pytest.mark.asyncio
async def test_live_gemini_video_analysis_probe() -> None:
    from app.core.config import get_settings
    from app.services.llm import GeminiLLMProvider
    from app.services.youtube import YouTubeClient

    s = get_settings()
    meta = await YouTubeClient(api_key=s.youtube_api_key or "").get_video("aircAruvnKk")
    llm = GeminiLLMProvider(api_key=s.gemini_api_key or "", model=s.gemini_model)
    runner = VideoAnalysisRunner(llm, short_fps=0.25, long_fps=0.25, quiz_questions_per_topic=3)
    res = await runner.run(
        VideoAnalysisInput(
            video_id=meta.video_id,
            video_url=f"https://www.youtube.com/watch?v={meta.video_id}",
            title=meta.title,
            duration_seconds=meta.duration_seconds,
            chapters=meta.chapters,
        )
    )
    assert res.validation.is_valid is True
    assert len(res.validation.topics) >= 2


def test_video_prompt_timestamp_clarity_gap_warning_and_note_sanitization() -> None:
    from app.services.pipeline.types import NoteKeyTerm, ValidatedTopic
    from app.services.pipeline.video_runner import (
        _build_video_notes_prompt,
        _build_video_quiz_prompt,
        _sanitize_note_timestamps,
        _validate_video_outline,
    )

    outline = ReconciledOutline(
        course_summary="Gap test",
        topics=[
            RawTopic(title="Part A", start_seconds=0.0, end_seconds=120.0),
            RawTopic(title="Part B", start_seconds=300.0, end_seconds=600.0),
        ],
    )
    validated = _validate_video_outline(outline, 600)
    assert validated.is_valid is True
    assert any(i.code == "coverage_gap" for i in validated.issues)

    topic = ValidatedTopic(
        id="topic-1",
        title="Weights and Biases",
        summary="Parameters of a neural network.",
        order_index=0,
        start_seconds=908.0,
        end_seconds=1120.0,
    )
    note = LessonNote(
        title="Notes",
        summary="Summary",
        key_terms=[
            NoteKeyTerm(term="Weight", definition="Connection strength", timestamp_seconds=950.0),
            NoteKeyTerm(term="BadMMSS", definition="Bogus seek time", timestamp_seconds=1740.0),
        ],
    )
    cleaned = _sanitize_note_timestamps(note, topic)
    assert cleaned.key_terms[0].timestamp_seconds == 950.0
    assert cleaned.key_terms[1].timestamp_seconds is None

    video = VideoAnalysisInput(
        video_id="aircAruvnKk",
        video_url="https://www.youtube.com/watch?v=aircAruvnKk",
        title="NN Ch1",
        duration_seconds=1120,
    )
    q_prompt = _build_video_quiz_prompt(video, topic, 3)
    n_prompt = _build_video_notes_prompt(video, topic)
    assert "15:08 (908s)" in q_prompt
    assert "18:40 (1120s)" in q_prompt
    assert "NEVER write MM:SS digits as an integer" in q_prompt
    assert "Patreon" in q_prompt
    assert "15:08 (908s)" in n_prompt
    assert "NEVER write MM:SS digits as an integer" in n_prompt
