"""User profile, preferences, JSON data export, and account deletion routes."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import clear_auth_cookies, get_current_user, validate_iana_timezone
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import ValidationError
from app.models.auth import User
from app.repositories.auth import UserPreferencesRepository
from app.repositories.course import CourseRepository, VideoRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.learning import (
    AssistantConversationRepository,
    AssistantMessageRepository,
    NoteRepository,
    QuizAttemptRepository,
    QuizRepository,
)
from app.repositories.progress import (
    DailyLearningSessionRepository,
    StreakFreezeRepository,
    StreakRepository,
    VideoWatchProgressRepository,
)
from app.repositories.schedule import StudyScheduleRepository
from app.schemas.auth import (
    ProfileUpdateRequest,
    UserPreferencesRead,
    UserPreferencesUpdate,
    UserRead,
)
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/profile", tags=["profile"])


def _user_read(user: User, db: Session) -> UserRead:
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    return UserRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
        preferences=UserPreferencesRead.model_validate(prefs),
    )


@router.get("", response_model=UserRead)
def get_profile(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    return _user_read(user, db)


@router.patch("", response_model=UserRead)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    db.commit()
    db.refresh(user)
    return _user_read(user, db)


@router.get("/preferences", response_model=UserPreferencesRead)
def get_preferences(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserPreferencesRead:
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    db.commit()
    return UserPreferencesRead.model_validate(prefs)


@router.patch("/preferences", response_model=UserPreferencesRead)
def update_preferences(
    payload: UserPreferencesUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserPreferencesRead:
    prefs_repo = UserPreferencesRepository(db)
    prefs = prefs_repo.get_or_create(user.id)
    updates = payload.model_dump(exclude_unset=True)

    if "timezone" in updates and updates["timezone"] is not None:
        updates["timezone"] = validate_iana_timezone(str(updates["timezone"]))

    if "preferred_study_days" in updates and updates["preferred_study_days"] is not None:
        days = sorted({int(d) for d in updates["preferred_study_days"]})
        if not days or any(d < 0 or d > 6 for d in days):
            raise ValidationError(
                "preferred_study_days must contain unique integers between 0 (Mon) and 6 (Sun).",
                code="invalid_study_days",
            )
        updates["preferred_study_days"] = days

    for field, value in updates.items():
        setattr(prefs, field, value)

    db.commit()
    db.refresh(prefs)
    return UserPreferencesRead.model_validate(prefs)


@router.get("/export")
def export_user_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Export all user-owned data as JSON without sensitive credentials or token hashes."""
    uid = user.id
    prefs = UserPreferencesRepository(db).get_for_user(uid)
    courses = CourseRepository(db).list_for_user(uid, limit=1000)
    videos = VideoRepository(db).list_for_user(uid, limit=2000)
    topics = TopicRepository(db).list_for_user(uid, limit=5000)
    lessons = LessonRepository(db).list_for_user(uid, limit=5000)
    schedules = StudyScheduleRepository(db).list_for_user(uid, limit=1000)
    notes = NoteRepository(db).list_for_user(uid, limit=5000)
    quizzes = QuizRepository(db).list_for_user(uid, limit=2000)
    attempts = QuizAttemptRepository(db).list_for_user(uid, limit=5000)
    progress = VideoWatchProgressRepository(db).list_for_user(uid, limit=2000)
    sessions = DailyLearningSessionRepository(db).list_for_user(uid, limit=5000)
    streak = StreakRepository(db).get_for_user(uid)
    freezes = StreakFreezeRepository(db).list_for_user(uid, limit=1000)
    conv_repo = AssistantConversationRepository(db)
    msg_repo = AssistantMessageRepository(db)
    conversations = conv_repo.list_for_user(uid, limit=1000)

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "created_at": user.created_at.isoformat(),
        },
        "preferences": UserPreferencesRead.model_validate(prefs).model_dump(mode="json")
        if prefs
        else None,
        "courses": [
            {
                "id": str(c.id),
                "title": c.title,
                "source_type": c.source_type.value,
                "source_url": c.source_url,
                "status": c.status.value,
                "total_duration_seconds": c.total_duration_seconds,
                "daily_target_minutes": c.daily_target_minutes,
            }
            for c in courses
        ],
        "videos": [
            {
                "id": str(v.id),
                "youtube_video_id": v.youtube_video_id,
                "title": v.title,
                "duration_seconds": v.duration_seconds,
            }
            for v in videos
        ],
        "topics": [
            {
                "id": str(t.id),
                "course_id": str(t.course_id),
                "title": t.title,
                "start_seconds": t.start_seconds,
                "end_seconds": t.end_seconds,
                "is_completed": t.is_completed,
            }
            for t in topics
        ],
        "lessons": [
            {
                "id": str(ls.id),
                "course_id": str(ls.course_id),
                "title": ls.title,
                "watch_coverage_pct": ls.watch_coverage_pct,
                "is_completed": ls.is_completed,
            }
            for ls in lessons
        ],
        "schedules": [
            {
                "id": str(s.id),
                "course_id": str(s.course_id),
                "version": s.version,
                "status": s.status.value,
                "target_daily_minutes": s.target_daily_minutes,
            }
            for s in schedules
        ],
        "notes": [
            {
                "id": str(n.id),
                "course_id": str(n.course_id),
                "title": n.title,
                "content_markdown": n.content_markdown,
                "timestamp_seconds": n.timestamp_seconds,
                "is_ai_generated": n.is_ai_generated,
            }
            for n in notes
        ],
        "quizzes": [{"id": str(q.id), "title": q.title} for q in quizzes],
        "quiz_attempts": [
            {
                "id": str(a.id),
                "quiz_id": str(a.quiz_id),
                "score_pct": a.score_pct,
                "correct_count": a.correct_count,
                "total_questions": a.total_questions,
                "completed_at": a.completed_at.isoformat(),
            }
            for a in attempts
        ],
        "video_progress": [
            {
                "video_id": str(p.video_id),
                "unique_watched_seconds": p.unique_watched_seconds,
                "coverage_pct": p.coverage_pct,
                "is_completed": p.is_completed,
            }
            for p in progress
        ],
        "daily_sessions": [
            {
                "local_date": s.local_date.isoformat(),
                "timezone_at_event": s.timezone_at_event,
                "unique_watched_seconds": s.unique_watched_seconds,
                "goal_met": s.goal_met,
            }
            for s in sessions
        ],
        "streak": {
            "current_streak": streak.current_streak if streak else 0,
            "longest_streak": streak.longest_streak if streak else 0,
            "total_learning_days": streak.total_learning_days if streak else 0,
        },
        "streak_freezes": [f.local_date.isoformat() for f in freezes],
        "conversations": [
            {
                "id": str(conv.id),
                "title": conv.title,
                "messages": [
                    {
                        "role": m.role.value,
                        "content": m.content,
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in msg_repo.list_for_conversation(uid, conv.id)
                ],
            }
            for conv in conversations
        ],
    }


@router.delete("", response_model=MessageResponse)
def delete_account(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Permanently delete the user account and cascade all owned records."""
    db.delete(user)
    db.commit()
    clear_auth_cookies(response, settings=settings)
    return MessageResponse(message="Account and all associated data have been deleted.")
