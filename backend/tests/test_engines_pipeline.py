"""Tests for LLM provider key checks, pipeline chunker/validator/runner, and assistant."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import TypeVar

import pytest
from app.services.assistant import (
    AssistantContext,
    CourseAssistantService,
    parse_timestamp_citations,
    slice_transcript_for_lesson,
)
from app.services.llm import (
    ClaudeLLMProvider,
    LLMProvider,
    LLMResult,
    MissingApiKeyError,
    TokenUsage,
)
from app.services.pipeline import (
    ChunkOutline,
    LessonNote,
    PipelineCheckpoint,
    PipelineRunner,
    QuizQuestionCandidate,
    RawSubtopic,
    RawTopic,
    ReconciledOutline,
    chunk_transcript,
    compute_cache_key,
    validate_and_snap_outline,
    verify_quiz_question,
)
from app.services.pipeline.types import QuizDraft
from app.services.transcripts import TranscriptData, TranscriptSegment, compute_transcript_hash
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


def _sample_transcript() -> TranscriptData:
    segs = [
        TranscriptSegment(0, "Today we introduce gradient descent optimization.", 0.0, 15.0),
        TranscriptSegment(1, "The learning rate controls each parameter update step.", 15.0, 35.0),
        TranscriptSegment(2, "If the step is too large the loss diverges rapidly.", 35.0, 60.0),
        TranscriptSegment(3, "Momentum accumulates past gradients to smooth updates.", 60.0, 90.0),
    ]
    full_text = " ".join(s.text for s in segs)
    return TranscriptData(
        segments=segs,
        full_text=full_text,
        has_timestamps=True,
        language="en",
        source="srt",
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=90.0,
    )


class _StubLLM(LLMProvider):
    def __init__(self, *, trigger_repair: bool = False) -> None:
        self.calls: list[str] = []
        self._trigger_repair = trigger_repair
        self._reconcile_calls = 0

    @property
    def model_name(self) -> str:
        return "stub-model-v1"

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        self.calls.append(schema.__name__)
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        if schema is ChunkOutline:
            out = ChunkOutline(
                chunk_index=0,
                topics=[
                    RawTopic(
                        title="Gradient Descent",
                        start_seconds=1.0,
                        end_seconds=59.0,
                        subtopics=[
                            RawSubtopic(title="Learning Rate", start_seconds=14.0, end_seconds=36.0)
                        ],
                    ),
                    RawTopic(
                        title="Momentum",
                        start_seconds=61.0,
                        end_seconds=89.0,
                        prerequisites=["Gradient Descent"],
                    ),
                ],
            )
            return LLMResult(value=out, model=self.model_name, usage=usage)  # type: ignore[return-value]

        if schema is ReconciledOutline:
            self._reconcile_calls += 1
            if self._trigger_repair and self._reconcile_calls == 1:
                # Deliberately invalid overlapping topics to test targeted repair retry.
                bad = ReconciledOutline(
                    topics=[
                        RawTopic(title="Gradient Descent", start_seconds=0.0, end_seconds=70.0),
                        RawTopic(title="Momentum", start_seconds=30.0, end_seconds=90.0),
                    ]
                )
                return LLMResult(value=bad, model=self.model_name, usage=usage)  # type: ignore[return-value]
            good = ReconciledOutline(
                course_summary="Optimization basics",
                topics=[
                    RawTopic(
                        title="Gradient Descent",
                        start_seconds=1.0,
                        end_seconds=59.0,
                        subtopics=[
                            RawSubtopic(title="Learning Rate", start_seconds=14.0, end_seconds=36.0)
                        ],
                    ),
                    RawTopic(
                        title="Momentum",
                        start_seconds=61.0,
                        end_seconds=89.0,
                        prerequisites=["Gradient Descent"],
                    ),
                ],
            )
            return LLMResult(value=good, model=self.model_name, usage=usage)  # type: ignore[return-value]

        if schema is LessonNote:
            note = LessonNote(
                title="Notes",
                summary="Key concepts from transcript.",
                key_points=["Learning rate controls update size."],
            )
            return LLMResult(value=note, model=self.model_name, usage=usage)  # type: ignore[return-value]

        if schema is QuizDraft:
            draft = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="What controls each update step?",
                        options=["Learning rate", "Batch count"],
                        correct_index=0,
                        explanation="Explicitly stated in lecture.",
                        evidence_quote="The learning rate controls each parameter update step",
                        evidence_timestamp=16.0,
                    )
                ]
            )
            return LLMResult(value=draft, model=self.model_name, usage=usage)  # type: ignore[return-value]

        raise AssertionError(f"Unexpected schema {schema}")

    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        return LLMResult(
            value="From the lecture: [00:15] Learning rate controls update steps.",
            model=self.model_name,
            usage=TokenUsage(input_tokens=40, output_tokens=20),
        )

    async def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        for part in ["From the lecture: ", "[00:15] ", "learning rate."]:
            yield part


@pytest.mark.asyncio
async def test_claude_provider_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    provider = ClaudeLLMProvider(api_key="")
    with pytest.raises(MissingApiKeyError):
        await provider.generate_text("hello")


@pytest.mark.asyncio
async def test_claude_provider_matches_anthropic_sdk_signatures() -> None:
    import inspect
    from types import SimpleNamespace

    from anthropic.resources.messages import AsyncMessages

    create_params = set(inspect.signature(AsyncMessages.create).parameters.keys())
    stream_params = set(inspect.signature(AsyncMessages.stream).parameters.keys())
    seen_create_kwargs: list[dict[str, object]] = []
    seen_stream_kwargs: list[dict[str, object]] = []

    class _FakeStreamCtx:
        async def __aenter__(self) -> _FakeStreamCtx:
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        @property
        def text_stream(self) -> AsyncIterator[str]:
            async def _gen() -> AsyncIterator[str]:
                yield "ok"

            return _gen()

    class _FakeMessages:
        async def create(self, **kwargs: object) -> object:
            seen_create_kwargs.append(kwargs)
            assert set(kwargs.keys()) <= create_params
            if "tools" in kwargs:
                return SimpleNamespace(
                    model="claude-sonnet-4-6",
                    stop_reason="tool_use",
                    usage=SimpleNamespace(input_tokens=10, output_tokens=5),
                    content=[
                        SimpleNamespace(
                            type="tool_use",
                            name="emit_structured_output",
                            input={"chunk_index": 0, "topics": []},
                        )
                    ],
                )
            return SimpleNamespace(
                model="claude-sonnet-4-6",
                stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=8, output_tokens=3),
                content=[SimpleNamespace(type="text", text="hello")],
            )

        def stream(self, **kwargs: object) -> _FakeStreamCtx:
            seen_stream_kwargs.append(kwargs)
            assert set(kwargs.keys()) <= stream_params
            return _FakeStreamCtx()

    provider = ClaudeLLMProvider(
        api_key="not-used",
        client=SimpleNamespace(messages=_FakeMessages()),
    )
    await provider.generate_structured(ChunkOutline, "prompt", system="sys")
    res = await provider.generate_text("prompt", system="sys")
    assert res.value == "hello"
    chunks = [c async for c in provider.stream_text("prompt", system="sys")]
    assert chunks == ["ok"]
    assert all("temperature" not in kw for kw in seen_create_kwargs + seen_stream_kwargs)
    assert provider.model_name == "claude-sonnet-4-6"


def test_chunk_transcript_overlap_within_bounds() -> None:
    segs = [
        TranscriptSegment(i, ("word " * 80).strip(), float(i * 10), float((i + 1) * 10))
        for i in range(40)
    ]
    tx = TranscriptData(
        segments=segs,
        full_text=" ".join(s.text for s in segs),
        has_timestamps=True,
        language="en",
        source="srt",
        transcript_hash="abc",
        duration_seconds=400.0,
    )
    chunks = chunk_transcript(tx, target_tokens=1000, max_tokens=1200, overlap_ratio=0.08)
    assert len(chunks) >= 2
    assert chunks[1].overlap_start_segment_index is not None
    # At least one segment overlaps between consecutive chunks.
    c0_indices = {s.index for s in chunks[0].segments}
    c1_indices = {s.index for s in chunks[1].segments}
    assert c0_indices & c1_indices
    assert chunks[1].segments[0].index <= chunks[0].segments[-1].index


def test_cache_key_is_deterministic_and_sensitive_to_inputs() -> None:
    k1 = compute_cache_key("vid1", "hash1", "v1.0.0", "model-a")
    k2 = compute_cache_key("vid1", "hash1", "v1.0.0", "model-a")
    k3 = compute_cache_key("vid1", "hash1", "v1.0.1", "model-a")
    assert k1 == k2
    assert k1 != k3


def test_validate_and_snap_outline_and_quiz_verifier() -> None:
    tx = _sample_transcript()
    outline = ReconciledOutline(
        topics=[
            RawTopic(title="Intro", start_seconds=2.0, end_seconds=58.0),
            RawTopic(
                title="Momentum", start_seconds=62.0, end_seconds=88.0, prerequisites=["Intro"]
            ),
        ]
    )
    result = validate_and_snap_outline(outline, tx, video_duration_seconds=90.0)
    assert result.is_valid is True
    assert result.topics[0].start_seconds == 0.0
    assert result.topics[0].end_seconds == 60.0
    assert result.topics[1].start_seconds == 60.0
    assert result.topics[1].end_seconds == 90.0
    assert result.topics[1].prerequisite_ids == ["topic-1"]

    good_q = QuizQuestionCandidate(
        question="What does momentum do?",
        options=["Smooths updates", "Deletes weights"],
        correct_index=0,
        explanation="Stated at 60s.",
        evidence_quote="Momentum accumulates past gradients to smooth updates",
        evidence_timestamp=62.0,
    )
    verified = verify_quiz_question(good_q, tx, topic_start=60.0, topic_end=90.0)
    assert verified.verified is True

    bad_q = QuizQuestionCandidate(
        question="Hallucinated?",
        options=["Yes", "No"],
        correct_index=0,
        explanation="Fake.",
        evidence_quote="This exact sentence was never spoken",
        evidence_timestamp=10.0,
    )
    unverified = verify_quiz_question(bad_q, tx, topic_start=0.0, topic_end=60.0)
    assert unverified.verified is False
    assert unverified.verification_issues


@pytest.mark.asyncio
async def test_pipeline_runner_repairs_and_resumes_from_checkpoint() -> None:
    tx = _sample_transcript()
    checkpoints: list[PipelineCheckpoint] = []

    llm = _StubLLM(trigger_repair=True)
    runner = PipelineRunner(
        llm, on_stage_complete=lambda cp: checkpoints.append(cp.model_copy(deep=True))
    )
    result = await runner.run("vid123", "Optimization 101", tx, video_duration_seconds=90.0)

    assert "completed" in result.stages_completed
    assert result.validation.is_valid is True
    assert llm.calls.count("ReconciledOutline") == 2  # initial + 1 repair
    assert len(result.notes) == 2
    assert len(result.quizzes) == 2
    assert result.input_tokens > 0

    # Resume from validating checkpoint skips earlier LLM passes.
    mid_cp = next(cp for cp in checkpoints if cp.current_stage == "validating")
    llm_resume = _StubLLM()
    runner2 = PipelineRunner(llm_resume)
    resumed = await runner2.run(
        "vid123", "Optimization 101", tx, video_duration_seconds=90.0, checkpoint=mid_cp
    )
    assert "ChunkOutline" not in llm_resume.calls
    assert "ReconciledOutline" not in llm_resume.calls
    assert len(resumed.notes) == 2


@pytest.mark.asyncio
async def test_assistant_grounding_citations_and_streaming() -> None:
    tx = _sample_transcript()
    sl = slice_transcript_for_lesson(tx, 15.0, 60.0)
    assert "learning rate" in sl
    ctx = AssistantContext(
        course_title="ML",
        lesson_title="Gradient Descent",
        transcript_slice=sl,
        lesson_notes="Key term: learning rate.",
        course_outline=["Gradient Descent", "Momentum"],
    )
    svc = CourseAssistantService(_StubLLM())
    resp = await svc.answer("What is the learning rate?", ctx)
    assert [c.seconds for c in resp.citations] == [15]
    assert "General background" in resp.system_prompt

    cites = parse_timestamp_citations("See [01:30] and [1:02:03] and again [01:30].")
    assert [(c.label, c.seconds) for c in cites] == [("01:30", 90), ("1:02:03", 3723)]

    chunks = [chunk async for chunk in svc.stream_answer("Explain", ctx)]
    assert "".join(chunks) == "From the lecture: [00:15] learning rate."
