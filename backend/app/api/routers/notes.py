"""User notes CRUD and Markdown export routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.errors import NotFoundError
from app.models.auth import User
from app.models.learning import Note
from app.repositories.course import CourseRepository, VideoRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.learning import NoteRepository
from app.schemas.common import MessageResponse
from app.schemas.learning import NoteCreateRequest, NoteRead, NoteUpdateRequest

router = APIRouter(prefix="/notes", tags=["notes"])


def _format_mmss(seconds: float) -> str:
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


@router.get("", response_model=list[NoteRead])
def list_notes(
    course_id: UUID | None = None,
    topic_id: UUID | None = None,
    lesson_id: UUID | None = None,
    is_ai_generated: bool | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NoteRead]:
    repo = NoteRepository(db)
    if course_id is not None:
        CourseRepository(db).get_or_raise(user.id, course_id)
        rows = repo.list_for_course(user.id, course_id, topic_id=topic_id, lesson_id=lesson_id)
    else:
        stmt = repo._base_select(user.id).order_by(desc(Note.is_pinned), desc(Note.updated_at))
        if topic_id is not None:
            stmt = stmt.where(Note.topic_id == topic_id)
        if lesson_id is not None:
            stmt = stmt.where(Note.lesson_id == lesson_id)
        rows = list(db.scalars(stmt.limit(limit).offset(offset)).all())
    if is_ai_generated is not None:
        rows = [n for n in rows if n.is_ai_generated == is_ai_generated]
    return [NoteRead.model_validate(n) for n in rows[:limit]]


@router.get("/export", response_class=PlainTextResponse)
def export_notes_markdown(
    course_id: UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    repo = NoteRepository(db)
    heading = "# Kramet Learn Notes Export\n"
    if course_id is not None:
        course = CourseRepository(db).get_or_raise(user.id, course_id)
        rows = repo.list_for_course(user.id, course_id)
        heading = f"# Notes — {course.title}\n"
    else:
        rows = repo.list_for_user(user.id, limit=1000)

    blocks = [heading]
    for note in rows:
        meta_parts: list[str] = []
        if note.timestamp_seconds is not None:
            meta_parts.append(f"Timestamp: `{_format_mmss(note.timestamp_seconds)}`")
        meta_parts.append("Source: AI" if note.is_ai_generated else "Source: Personal")
        blocks.append(f"## {note.title}\n_{' · '.join(meta_parts)}_\n\n{note.content_markdown}\n")

    filename = "kramet-learn-notes.md"
    return PlainTextResponse(
        content="\n".join(blocks),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("", response_model=NoteRead, status_code=201)
def create_note(
    payload: NoteCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteRead:
    CourseRepository(db).get_or_raise(user.id, payload.course_id)
    if payload.video_id is not None:
        VideoRepository(db).get_or_raise(user.id, payload.video_id)
    if payload.topic_id is not None:
        TopicRepository(db).get_or_raise(user.id, payload.topic_id)
    if payload.lesson_id is not None:
        LessonRepository(db).get_or_raise(user.id, payload.lesson_id)

    note = NoteRepository(db).add(
        Note(
            user_id=user.id,
            course_id=payload.course_id,
            video_id=payload.video_id,
            topic_id=payload.topic_id,
            lesson_id=payload.lesson_id,
            title=payload.title.strip(),
            content_markdown=payload.content_markdown,
            key_terms=list(payload.key_terms),
            timestamp_seconds=payload.timestamp_seconds,
            is_ai_generated=False,
            is_pinned=payload.is_pinned,
        )
    )
    db.commit()
    db.refresh(note)
    return NoteRead.model_validate(note)


@router.patch("/{note_id}", response_model=NoteRead)
def update_note(
    note_id: UUID,
    payload: NoteUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteRead:
    note = NoteRepository(db).get_or_raise(user.id, note_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(note, field, value)
    db.commit()
    db.refresh(note)
    return NoteRead.model_validate(note)


@router.delete("/{note_id}", response_model=MessageResponse)
def delete_note(
    note_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    if not NoteRepository(db).delete_by_id(user.id, note_id):
        raise NotFoundError("Note not found", code="notes_not_found")
    db.commit()
    return MessageResponse(message="Note deleted.")
