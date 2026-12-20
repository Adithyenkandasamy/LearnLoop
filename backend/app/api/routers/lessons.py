"""Lesson detail and manual completion override routes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.auth import User
from app.models.progress import DailyLearningSession
from app.models.schedule import ScheduleDayItem
from app.repositories.auth import UserPreferencesRepository
from app.repositories.course import TranscriptRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.learning import NoteRepository, QuizAttemptRepository, QuizRepository
from app.repositories.progress import DailyLearningSessionRepository
from app.schemas.curriculum import LessonRead
from app.schemas.learning import NoteRead
from app.services.progress.streaks import record_learning_event

router = APIRouter(prefix="/lessons", tags=["lessons"])


@router.get("/{lesson_id}")
def get_lesson_detail(
    lesson_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return lesson detail with notes, objectives, quiz summary, and transcript slice info."""
    lesson = LessonRepository(db).get_or_raise(user.id, lesson_id)
    topic = TopicRepository(db).get_by_id(user.id, lesson.topic_id)
    all_notes = NoteRepository(db).list_for_course(
        user.id, lesson.course_id, lesson_id=lesson.id
    )
    ai_notes = [
        NoteRead.model_validate(n).model_dump(mode="json")
        for n in all_notes
        if n.is_ai_generated
    ]
    user_notes = [
        NoteRead.model_validate(n).model_dump(mode="json")
        for n in all_notes
        if not n.is_ai_generated
    ]

    quizzes = QuizRepository(db).list_for_course(
        user.id, lesson.course_id, topic_id=lesson.topic_id
    )
    lesson_quiz = next(
        (q for q in quizzes if q.lesson_id == lesson.id),
        quizzes[0] if quizzes else None,
    )
    quiz_summary: dict[str, object] | None = None
    if lesson_quiz is not None:
        attempts = QuizAttemptRepository(db).list_for_quiz(user.id, lesson_quiz.id)
        best_score = max((a.score_pct for a in attempts), default=None)
        quiz_summary = {
            "quiz_id": str(lesson_quiz.id),
            "title": lesson_quiz.title,
            "attempt_count": len(attempts),
            "best_score_pct": best_score,
            "latest_score_pct": attempts[0].score_pct if attempts else None,
        }

    transcript = TranscriptRepository(db).get_latest_for_video(user.id, lesson.video_id)
    transcript_meta: dict[str, object] | None = None
    if transcript is not None:
        slice_segments = [
            seg
            for seg in (transcript.segments or [])
            if seg.get("start_seconds") is not None
            and float(str(seg.get("end_seconds") or seg.get("start_seconds")))
            >= lesson.start_seconds
            and float(str(seg["start_seconds"])) <= lesson.end_seconds
        ]
        seg_count = (
            len(slice_segments)
            if transcript.has_timestamps
            else len(transcript.segments or [])
        )
        transcript_meta = {
            "transcript_id": str(transcript.id),
            "source": transcript.source.value,
            "language": transcript.language,
            "has_timestamps": transcript.has_timestamps,
            "segment_count": seg_count,
        }

    return {
        **LessonRead.model_validate(lesson).model_dump(mode="json"),
        "topic_title": topic.title if topic else None,
        "topic_summary": topic.summary if topic else None,
        "learning_objectives": list(topic.learning_objectives or []) if topic else [],
        "key_terms": list(topic.key_terms or []) if topic else [],
        "ai_notes": ai_notes,
        "user_notes": user_notes,
        "quiz_summary": quiz_summary,
        "transcript": transcript_meta,
    }


@router.post("/{lesson_id}/complete", response_model=LessonRead)
def mark_lesson_completed(
    lesson_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LessonRead:
    """Manually mark a lesson as completed and update topic/schedule/session counters."""
    lesson = LessonRepository(db).get_or_raise(user.id, lesson_id)
    was_completed = lesson.is_completed
    lesson.is_completed = True

    if not was_completed:
        # Mark matching schedule day items completed.
        items = db.scalars(
            select(ScheduleDayItem).where(
                ScheduleDayItem.user_id == user.id,
                ScheduleDayItem.lesson_id == lesson.id,
            )
        ).all()
        for item in items:
            item.is_completed = True

        # Check if all lessons in parent topic are now completed.
        siblings = LessonRepository(db).list_for_topic(user.id, lesson.topic_id)
        if siblings and all(s.is_completed for s in siblings):
            topic = TopicRepository(db).get_by_id(user.id, lesson.topic_id)
            if topic is not None:
                topic.is_completed = True

        prefs = UserPreferencesRepository(db).get_or_create(user.id)
        ev = record_learning_event(datetime.now(UTC), prefs.timezone, 0.0)
        sess_repo = DailyLearningSessionRepository(db)
        session_row = sess_repo.get_for_date(user.id, ev.local_date)
        if session_row is None:
            session_row = sess_repo.add(
                DailyLearningSession(
                    user_id=user.id,
                    local_date=ev.local_date,
                    timezone_at_event=ev.timezone_name,
                    goal_minutes=prefs.daily_goal_minutes,
                    lessons_completed=1,
                )
            )
        else:
            session_row.lessons_completed += 1

    db.commit()
    db.refresh(lesson)
    return LessonRead.model_validate(lesson)
