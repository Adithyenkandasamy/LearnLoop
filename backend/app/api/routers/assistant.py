"""Grounded AI study assistant routes with SSE streaming and timestamp citations."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.db import get_db, get_sessionmaker
from app.core.errors import ServiceDisabledError
from app.core.rate_limit import limiter
from app.models.auth import User
from app.models.enums import AssistantRole
from app.models.learning import AssistantConversation, AssistantMessage
from app.repositories.course import CourseRepository, TranscriptRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.learning import (
    AssistantConversationRepository,
    AssistantMessageRepository,
    NoteRepository,
)
from app.schemas.learning import (
    AssistantConversationRead,
    AssistantMessageCreateRequest,
    AssistantMessageRead,
)
from app.services.assistant.service import (
    AssistantContext,
    CourseAssistantService,
    parse_timestamp_citations,
    slice_transcript_for_lesson,
)
from app.services.byok.service import BYOKService
from app.services.llm.provider import LLMError, MissingApiKeyError
from app.services.transcripts.provider import TranscriptData, TranscriptSegment

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/lessons/{lesson_id}/assistant", tags=["assistant"])


def _get_or_create_conversation(
    db: Session,
    user_id: UUID,
    course_id: UUID,
    topic_id: UUID,
    lesson_id: UUID,
    title: str,
) -> AssistantConversation:
    conv_repo = AssistantConversationRepository(db)
    existing = next(
        (c for c in conv_repo.list_for_course(user_id, course_id) if c.lesson_id == lesson_id),
        None,
    )
    if existing is not None:
        return existing
    return conv_repo.add(
        AssistantConversation(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
            lesson_id=lesson_id,
            title=f"Study chat: {title}"[:240],
        )
    )


@router.get("", response_model=AssistantConversationRead)
def get_lesson_conversation(
    lesson_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssistantConversationRead:
    lesson = LessonRepository(db).get_or_raise(user.id, lesson_id)
    conv = _get_or_create_conversation(
        db, user.id, lesson.course_id, lesson.topic_id, lesson.id, lesson.title
    )
    messages = AssistantMessageRepository(db).list_for_conversation(user.id, conv.id)
    db.commit()
    return AssistantConversationRead(
        id=conv.id,
        user_id=conv.user_id,
        course_id=conv.course_id,
        topic_id=conv.topic_id,
        lesson_id=conv.lesson_id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[AssistantMessageRead.model_validate(m) for m in messages],
    )


@router.post("/messages")
@limiter.limit(lambda: get_settings().rate_limit_ai)
async def send_assistant_message(
    request: Request,
    lesson_id: UUID,
    payload: AssistantMessageCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EventSourceResponse:
    """Stream a grounded assistant answer via SSE using the caller's BYOK LLM provider."""
    byok_service = BYOKService(db, settings=settings)
    try:
        llm = byok_service.resolve_llm_provider(user.id, operation="assistant")
    except MissingApiKeyError as exc:
        raise ServiceDisabledError(exc.message, code=exc.code) from exc

    lesson = LessonRepository(db).get_or_raise(user.id, lesson_id)
    course = CourseRepository(db).get_or_raise(user.id, lesson.course_id)
    conv = _get_or_create_conversation(
        db, user.id, course.id, lesson.topic_id, lesson.id, lesson.title
    )
    msg_repo = AssistantMessageRepository(db)
    history_rows = msg_repo.list_for_conversation(user.id, conv.id)
    history = [
        ("user" if m.role == AssistantRole.USER else "assistant", m.content)
        for m in history_rows[-6:]
        if m.role in (AssistantRole.USER, AssistantRole.ASSISTANT)
    ]

    notes = NoteRepository(db).list_for_course(user.id, course.id, lesson_id=lesson.id)
    notes_text = "\n\n".join(f"### {n.title}\n{n.content_markdown}" for n in notes) or None
    topic = TopicRepository(db).get_by_id(user.id, lesson.topic_id)
    outline = [t.title for t in TopicRepository(db).list_for_course(user.id, course.id)]
    transcript_row = TranscriptRepository(db).get_latest_for_video(user.id, lesson.video_id)
    if transcript_row is not None:
        segments = [
            TranscriptSegment(
                index=idx,
                text=str(seg.get("text", "")),
                start_seconds=float(str(seg["start_seconds"]))
                if seg.get("start_seconds") is not None
                else None,
                end_seconds=float(str(seg["end_seconds"]))
                if seg.get("end_seconds") is not None
                else None,
            )
            for idx, seg in enumerate(transcript_row.segments or [])
        ]
        tdata = TranscriptData(
            segments=segments,
            full_text=transcript_row.raw_text,
            has_timestamps=transcript_row.has_timestamps,
            language=transcript_row.language,
            source=transcript_row.source.value,
            transcript_hash=transcript_row.content_hash,
        )
        transcript_slice = slice_transcript_for_lesson(
            tdata, lesson.start_seconds, lesson.end_seconds
        )
    else:
        context_parts = [
            "(No raw verbatim transcript is attached; this lesson was analyzed directly "
            "from the YouTube video via Gemini. Do NOT fabricate verbatim quotes — rely "
            "only on the structured lecture notes, objectives, and key terms below, and "
            "clearly separate general background.)"
        ]
        if topic is not None:
            if topic.summary:
                context_parts.append(f"Topic summary: {topic.summary}")
            if topic.learning_objectives:
                objs = "\n".join(f"- {obj}" for obj in topic.learning_objectives)
                context_parts.append(f"Learning objectives:\n{objs}")
            if topic.key_terms:
                context_parts.append(f"Key terms: {', '.join(topic.key_terms)}")
        transcript_slice = "\n\n".join(context_parts)

    msg_repo.add(
        AssistantMessage(
            user_id=user.id,
            conversation_id=conv.id,
            role=AssistantRole.USER,
            content=payload.content.strip(),
        )
    )
    user_id = user.id
    conv_id = conv.id
    db.commit()

    context = AssistantContext(
        course_title=course.title,
        lesson_title=lesson.title,
        transcript_slice=transcript_slice,
        lesson_start_seconds=lesson.start_seconds,
        lesson_end_seconds=lesson.end_seconds,
        lesson_notes=notes_text,
        course_outline=outline,
        conversation_history=history,  # type: ignore[arg-type]
    )

    service = CourseAssistantService(llm)

    async def event_stream() -> AsyncIterator[dict[str, str]]:
        chunks: list[str] = []
        try:
            async for delta in service.stream_answer(payload.content, context):
                chunks.append(delta)
                yield {"event": "delta", "data": json.dumps({"text": delta})}
        except LLMError as exc:
            logger.warning("Assistant LLM error for conversation %s (code=%s)", conv_id, exc.code)
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "code": exc.code,
                        "message": (
                            "The AI provider could not complete this request. Please try again."
                        ),
                    }
                ),
            }
            return
        except Exception:
            logger.exception("Assistant streaming failed for conversation %s", conv_id)
            yield {
                "event": "error",
                "data": json.dumps(
                    {
                        "code": "assistant_stream_error",
                        "message": "An unexpected error occurred while generating the reply.",
                    }
                ),
            }
            return

        full_text = "".join(chunks)
        citations = [
            {
                "label": c.label,
                "timestamp_seconds": c.seconds,
                "source_type": "transcript",
            }
            for c in parse_timestamp_citations(full_text)
        ]
        factory = get_sessionmaker()
        with factory() as save_db:
            AssistantMessageRepository(save_db).add(
                AssistantMessage(
                    user_id=user_id,
                    conversation_id=conv_id,
                    role=AssistantRole.ASSISTANT,
                    content=full_text,
                    citations=citations,
                )
            )
            save_db.commit()
        yield {"event": "done", "data": json.dumps({"text": full_text, "citations": citations})}

    return EventSourceResponse(event_stream())
