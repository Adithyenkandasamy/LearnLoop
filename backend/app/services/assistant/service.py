"""Grounded RAG course assistant over lesson transcript slice, notes, and outline."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Literal

from app.services.llm.provider import LLMProvider, TokenUsage
from app.services.pipeline.chunker import format_segment_line
from app.services.transcripts.provider import TranscriptData

_CITATION_RE = re.compile(r"\[(?P<ts>(?:\d{1,2}:)?\d{1,2}:\d{2})\]")


@dataclass(frozen=True, slots=True)
class Citation:
    raw: str
    seconds: int
    label: str


@dataclass(slots=True)
class AssistantContext:
    course_title: str
    lesson_title: str
    transcript_slice: str
    lesson_start_seconds: float | None = None
    lesson_end_seconds: float | None = None
    lesson_notes: str | None = None
    course_outline: list[str] = field(default_factory=list)
    conversation_history: list[tuple[Literal["user", "assistant"], str]] = field(
        default_factory=list
    )


@dataclass(frozen=True, slots=True)
class AssistantResponse:
    text: str
    citations: list[Citation]
    usage: TokenUsage
    model: str
    system_prompt: str


def _clock_to_seconds(ts: str) -> int:
    parts = [int(p) for p in ts.split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def parse_timestamp_citations(text: str) -> list[Citation]:
    """Extract deduplicated `[MM:SS]` or `[H:MM:SS]` citations preserving order."""
    seen: set[int] = set()
    citations: list[Citation] = []
    for match in _CITATION_RE.finditer(text):
        ts = match.group("ts")
        secs = _clock_to_seconds(ts)
        if secs in seen:
            continue
        seen.add(secs)
        citations.append(Citation(raw=match.group(0), seconds=secs, label=ts))
    return citations


def slice_transcript_for_lesson(
    transcript: TranscriptData,
    start_seconds: float | None,
    end_seconds: float | None,
    *,
    padding_seconds: float = 15.0,
    max_chars: int = 18_000,
) -> str:
    """Extract the timestamped transcript slice relevant to the current lesson."""
    if not transcript.has_timestamps or start_seconds is None or end_seconds is None:
        return transcript.full_text[:max_chars]

    lo = max(0.0, start_seconds - padding_seconds)
    hi = end_seconds + padding_seconds
    lines = [
        format_segment_line(seg, has_timestamps=True)
        for seg in transcript.segments
        if seg.start_seconds is not None
        and (seg.end_seconds or seg.start_seconds) >= lo
        and seg.start_seconds <= hi
    ]
    joined = "\n".join(lines)
    return joined[:max_chars] if joined else transcript.full_text[:max_chars]


def build_grounded_system_prompt(context: AssistantContext) -> str:
    """Build strict grounding system instructions separating lecture facts vs background."""
    outline_block = (
        "\n".join(f"- {item}" for item in context.course_outline)
        if context.course_outline
        else "(No outline provided.)"
    )
    notes_block = context.lesson_notes.strip() if context.lesson_notes else "(No notes available.)"
    return (
        "You are Kramet Learn's grounded study assistant. Answer the learner's question "
        "strictly using the provided lecture context.\n\n"
        "GROUNDING RULES:\n"
        "1. Clearly separate your answer into two sections whenever both apply:\n"
        "   - **From the lecture**: Facts explicitly stated in the transcript slice or notes, "
        "citing exact timestamps inline like [12:34] copied directly from the transcript.\n"
        "   - **General background**: Helpful extra context NOT stated in the lecture, clearly "
        "marked as general knowledge.\n"
        "2. Never invent, estimate, or alter timestamps. If the lecture transcript has no "
        "timestamps or does not cover a point, say so explicitly.\n"
        "3. Keep explanations concise, accurate, and tailored to the current lesson.\n\n"
        f"COURSE: {context.course_title}\n"
        f"CURRENT LESSON: {context.lesson_title}\n\n"
        f"COURSE OUTLINE:\n{outline_block}\n\n"
        f"LESSON NOTES:\n{notes_block}\n\n"
        f"TRANSCRIPT SLICE:\n{context.transcript_slice}"
    )


def _format_user_prompt(question: str, context: AssistantContext) -> str:
    if not context.conversation_history:
        return question.strip()
    history_lines = [
        f"{role.capitalize()}: {content.strip()}"
        for role, content in context.conversation_history[-6:]
    ]
    return (
        "Recent conversation:\n"
        + "\n".join(history_lines)
        + f"\n\nLearner question: {question.strip()}"
    )


class CourseAssistantService:
    """Grounded RAG assistant powered by any pluggable LLMProvider."""

    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def answer(
        self,
        question: str,
        context: AssistantContext,
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AssistantResponse:
        system_prompt = build_grounded_system_prompt(context)
        user_prompt = _format_user_prompt(question, context)
        result = await self._llm.generate_text(
            user_prompt,
            system=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return AssistantResponse(
            text=result.value,
            citations=parse_timestamp_citations(result.value),
            usage=result.usage,
            model=result.model,
            system_prompt=system_prompt,
        )

    async def stream_answer(
        self,
        question: str,
        context: AssistantContext,
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        system_prompt = build_grounded_system_prompt(context)
        user_prompt = _format_user_prompt(question, context)
        async for chunk in self._llm.stream_text(
            user_prompt,
            system=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        ):
            yield chunk
