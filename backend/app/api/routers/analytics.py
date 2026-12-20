"""Real aggregated learning analytics routes (zero fake/placeholder data)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.auth import User
from app.models.enums import CourseStatus
from app.repositories.auth import UserPreferencesRepository
from app.repositories.course import CourseRepository, CourseVideoRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.learning import QuizAttemptRepository, QuizRepository
from app.repositories.progress import (
    DailyLearningSessionRepository,
    StreakFreezeRepository,
    VideoWatchProgressRepository,
)
from app.services.progress.streaks import LearningEventRecord, compute_streaks

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("")
def get_analytics_summary(
    days: int = Query(default=30, ge=7, le=365),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Compute real aggregated analytics scoped strictly to the authenticated user."""
    uid = user.id
    prefs = UserPreferencesRepository(db).get_or_create(uid)
    now_utc = datetime.now(UTC)
    today_local = now_utc.astimezone(ZoneInfo(prefs.timezone)).date()
    range_start = today_local - timedelta(days=days - 1)

    courses = CourseRepository(db).list_for_user(uid, limit=1000)
    cv_repo = CourseVideoRepository(db)
    lesson_repo = LessonRepository(db)
    topic_repo = TopicRepository(db)
    prog_repo = VideoWatchProgressRepository(db)
    quiz_repo = QuizRepository(db)
    attempt_repo = QuizAttemptRepository(db)

    all_progress = prog_repo.list_for_user(uid, limit=5000)
    progress_by_video = {p.video_id: p for p in all_progress}
    total_unique_seconds = sum(p.unique_watched_seconds for p in all_progress)

    all_attempts = attempt_repo.list_for_user(uid, limit=5000)
    all_quizzes = quiz_repo.list_for_user(uid, limit=2000)
    quiz_by_id = {q.id: q for q in all_quizzes}

    best_score_by_topic: dict[UUID, float] = {}
    attempts_by_course: dict[UUID, list[float]] = {}
    for att in all_attempts:
        quiz = quiz_by_id.get(att.quiz_id)
        if quiz is None:
            continue
        attempts_by_course.setdefault(quiz.course_id, []).append(att.score_pct)
        if quiz.topic_id is not None:
            prev = best_score_by_topic.get(quiz.topic_id)
            if prev is None or att.score_pct > prev:
                best_score_by_topic[quiz.topic_id] = att.score_pct

    total_lessons_completed = 0
    topics_mastered = 0
    completed_courses = 0
    course_summaries: list[dict[str, object]] = []
    quiz_by_topic: list[dict[str, object]] = []

    for c in courses:
        lessons = lesson_repo.list_for_course(uid, c.id)
        topics = topic_repo.list_for_course(uid, c.id)
        c_lessons_done = sum(1 for ls in lessons if ls.is_completed)
        total_lessons_completed += c_lessons_done
        if lessons and c_lessons_done == len(lessons):
            completed_courses += 1

        c_watched = 0.0
        for cv in cv_repo.list_for_course(uid, c.id):
            p = progress_by_video.get(cv.video_id)
            if p is not None:
                c_watched += p.unique_watched_seconds

        completion_pct = (
            round(min(100.0, (c_watched / c.total_duration_seconds) * 100.0), 2)
            if c.total_duration_seconds > 0
            else (round((c_lessons_done / len(lessons)) * 100.0, 2) if lessons else 0.0)
        )
        c_scores = attempts_by_course.get(c.id, [])
        c_avg_quiz = round(sum(c_scores) / len(c_scores), 2) if c_scores else None
        course_summaries.append(
            {
                "course_id": str(c.id),
                "title": c.title,
                "total_duration_seconds": c.total_duration_seconds,
                "watched_seconds": round(c_watched, 2),
                "completion_pct": completion_pct,
                "lessons_completed": c_lessons_done,
                "lessons_total": len(lessons),
                "average_quiz_score_pct": c_avg_quiz,
            }
        )

        for t in topics:
            best_score = best_score_by_topic.get(t.id)
            mastered = bool(t.is_completed and best_score is not None and best_score >= 70.0)
            if mastered:
                topics_mastered += 1
            if best_score is not None:
                quiz_by_topic.append(
                    {
                        "topic_id": str(t.id),
                        "course_id": str(c.id),
                        "topic_title": t.title,
                        "best_score_pct": round(best_score, 2),
                        "is_completed": t.is_completed,
                        "mastered": mastered,
                    }
                )

    sess_repo = DailyLearningSessionRepository(db)
    all_sessions = sess_repo.list_in_range(uid, today_local - timedelta(days=365), today_local)
    freeze_rows = StreakFreezeRepository(db).list_in_range(
        uid, today_local - timedelta(days=365), today_local
    )
    streak = compute_streaks(
        [
            LearningEventRecord(
                utc_timestamp=now_utc,
                local_date=s.local_date,
                timezone_name=s.timezone_at_event,
                unique_watched_seconds=s.unique_watched_seconds,
            )
            for s in all_sessions
        ],
        daily_goal_minutes=prefs.daily_goal_minutes,
        now_utc=now_utc,
        current_timezone=prefs.timezone,
        weekly_target_days=prefs.weekly_goal_days,
        existing_freezes=[f.local_date for f in freeze_rows],
    )

    trend_sessions = [s for s in all_sessions if s.local_date >= range_start]
    total_range_minutes = sum(s.unique_watched_seconds / 60.0 for s in trend_sessions)
    avg_daily_minutes = round(total_range_minutes / max(days, 1), 2)

    week_start = today_local - timedelta(days=today_local.weekday())
    by_date = {s.local_date: s for s in all_sessions}
    weekly_activity = [
        {
            "local_date": (week_start + timedelta(days=offset)).isoformat(),
            "watched_minutes": round(
                by_date[week_start + timedelta(days=offset)].unique_watched_seconds / 60.0, 2
            )
            if (week_start + timedelta(days=offset)) in by_date
            else 0.0,
            "goal_met": (week_start + timedelta(days=offset)) in set(streak.completed_dates),
        }
        for offset in range(7)
    ]

    overall_avg_quiz = (
        round(sum(a.score_pct for a in all_attempts) / len(all_attempts), 2)
        if all_attempts
        else None
    )

    return {
        "total_hours": round(total_unique_seconds / 3600.0, 2),
        "total_unique_watched_minutes": round(total_unique_seconds / 60.0, 2),
        "total_courses": len(courses),
        "active_courses": sum(
            1 for c in courses if c.status in (CourseStatus.READY, CourseStatus.PROCESSING)
        ),
        "completed_courses": completed_courses,
        "total_lessons_completed": total_lessons_completed,
        "topics_mastered": topics_mastered,
        "avg_daily_study_minutes": avg_daily_minutes,
        "total_quizzes_attempted": len(all_attempts),
        "average_quiz_score_pct": overall_avg_quiz,
        "current_streak": streak.current_streak,
        "longest_streak": streak.longest_streak,
        "total_learning_days": streak.total_learning_days,
        "weekly_goal_days": prefs.weekly_goal_days,
        "weekly_days_completed": streak.weekly_completed_days,
        "weekly_activity": weekly_activity,
        "daily_trend": [
            {
                "local_date": s.local_date.isoformat(),
                "watched_minutes": round(s.unique_watched_seconds / 60.0, 2),
                "goal_minutes": s.goal_minutes,
                "goal_met": s.goal_met,
            }
            for s in trend_sessions
        ],
        "courses": course_summaries,
        "quiz_performance_by_topic": quiz_by_topic,
    }
