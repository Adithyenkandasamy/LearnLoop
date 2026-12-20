"""Playback heartbeat ingestion and video/course watch progress routes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, validate_iana_timezone
from app.core.db import get_db
from app.core.errors import ValidationError
from app.models.auth import User
from app.models.enums import FreezeReason
from app.models.progress import (
    DailyLearningSession,
    StreakFreeze,
)
from app.models.progress import WatchInterval as WatchIntervalModel
from app.repositories.auth import UserPreferencesRepository
from app.repositories.course import CourseRepository, CourseVideoRepository, VideoRepository
from app.repositories.curriculum import LessonRepository, TopicRepository
from app.repositories.progress import (
    DailyLearningSessionRepository,
    StreakFreezeRepository,
    StreakRepository,
    VideoWatchProgressRepository,
    WatchIntervalRepository,
)
from app.schemas.progress import VideoWatchProgressRead, WatchHeartbeatRequest
from app.services.progress.intervals import (
    HeartbeatEvent,
    WatchInterval,
    coverage_ratio,
    is_lesson_completed,
    validate_heartbeat,
)
from app.services.progress.streaks import (
    LearningEventRecord,
    compute_streaks,
    record_learning_event,
)

router = APIRouter(prefix="/progress", tags=["progress"])


@router.post("/heartbeat")
def record_heartbeat(
    payload: WatchHeartbeatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate playback heartbeat (2x cap, idempotent, 0 rewatch credit)."""
    video = VideoRepository(db).get_or_raise(user.id, payload.video_id)
    if payload.lesson_id is not None:
        LessonRepository(db).get_or_raise(user.id, payload.lesson_id)
    tz_name = validate_iana_timezone(payload.event_timezone)

    wi_repo = WatchIntervalRepository(db)
    prog_repo = VideoWatchProgressRepository(db)
    progress = prog_repo.get_or_create(user.id, video.id)

    # Idempotency check against DB unique constraint (user_id, session_id, sequence_num).
    existing_dup = wi_repo.get_by_idempotency_key(user.id, payload.session_id, payload.sequence_num)
    if existing_dup is not None:
        return {
            "accepted": True,
            "is_duplicate": True,
            "credited_seconds": 0.0,
            "progress": VideoWatchProgressRead.model_validate(progress).model_dump(mode="json"),
        }

    existing_intervals = [
        WatchInterval(float(pair[0]), float(pair[1]))
        for pair in (progress.merged_intervals or [])
        if isinstance(pair, list) and len(pair) == 2
    ]
    seen_keys: set[tuple[str, int]] = set()
    event = HeartbeatEvent(
        session_id=payload.session_id,
        seq=payload.sequence_num,
        start_seconds=payload.start_seconds,
        end_seconds=payload.end_seconds,
        wall_clock_seconds=payload.wall_clock_seconds,
        playback_rate=payload.playback_rate,
        lesson_duration_seconds=float(video.duration_seconds)
        if video.duration_seconds > 0
        else None,
        recorded_at_utc=datetime.now(UTC),
    )
    result = validate_heartbeat(event, existing_intervals, seen_keys)
    if not result.accepted or result.effective_interval is None:
        raise ValidationError(
            result.rejection_reason or "Invalid watch heartbeat",
            code="invalid_heartbeat",
        )

    now_utc = datetime.now(UTC)
    ev_record = record_learning_event(now_utc, tz_name, result.credited_seconds)

    wi_repo.add(
        WatchIntervalModel(
            user_id=user.id,
            video_id=video.id,
            lesson_id=payload.lesson_id,
            session_id=payload.session_id,
            sequence_num=payload.sequence_num,
            start_seconds=result.effective_interval.start_seconds,
            end_seconds=result.effective_interval.end_seconds,
            credited_seconds=result.credited_seconds,
            playback_rate=result.capped_playback_rate,
            event_timezone=tz_name,
            local_date=ev_record.local_date,
            recorded_at=now_utc,
        )
    )

    progress.merged_intervals = [[i.start_seconds, i.end_seconds] for i in result.merged_intervals]
    progress.unique_watched_seconds = sum(i.duration_seconds for i in result.merged_intervals)
    progress.last_position_seconds = max(
        progress.last_position_seconds, result.effective_interval.end_seconds
    )
    progress.last_watched_at = now_utc
    if video.duration_seconds > 0:
        progress.coverage_pct = round(
            coverage_ratio(result.merged_intervals, float(video.duration_seconds)) * 100.0, 2
        )
        progress.is_completed = is_lesson_completed(
            result.merged_intervals, float(video.duration_seconds)
        )

    # Update lesson coverage for all lessons linked to this video.
    lessons = [
        ls
        for ls in LessonRepository(db).list_for_user(user.id, limit=2000)
        if ls.video_id == video.id
    ]
    for lesson in lessons:
        sliced: list[WatchInterval] = []
        for iv in result.merged_intervals:
            lo = max(iv.start_seconds, lesson.start_seconds)
            hi = min(iv.end_seconds, lesson.end_seconds)
            if hi > lo:
                sliced.append(WatchInterval(lo, hi))
        if lesson.duration_seconds > 0:
            lesson.watch_coverage_pct = round(
                coverage_ratio(sliced, lesson.duration_seconds) * 100.0, 2
            )
            if is_lesson_completed(sliced, lesson.duration_seconds):
                lesson.is_completed = True
                siblings = LessonRepository(db).list_for_topic(user.id, lesson.topic_id)
                if siblings and all(s.is_completed for s in siblings):
                    topic = TopicRepository(db).get_by_id(user.id, lesson.topic_id)
                    if topic is not None:
                        topic.is_completed = True

    # Update daily session using immutable event-time local_date.
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    sess_repo = DailyLearningSessionRepository(db)
    session_row = sess_repo.get_for_date(user.id, ev_record.local_date)
    if session_row is None:
        session_row = sess_repo.add(
            DailyLearningSession(
                user_id=user.id,
                local_date=ev_record.local_date,
                timezone_at_event=tz_name,
                unique_watched_seconds=result.credited_seconds,
                goal_minutes=prefs.daily_goal_minutes,
                goal_met=result.credited_seconds >= prefs.daily_goal_minutes * 60,
            )
        )
    else:
        session_row.unique_watched_seconds += result.credited_seconds
        session_row.goal_met = session_row.unique_watched_seconds >= session_row.goal_minutes * 60

    # Recompute and persist streaks.
    history_rows = sess_repo.list_in_range(
        user.id,
        ev_record.local_date - timedelta(days=365),
        ev_record.local_date,
    )
    events = [
        LearningEventRecord(
            utc_timestamp=now_utc,
            local_date=row.local_date,
            timezone_name=row.timezone_at_event,
            unique_watched_seconds=row.unique_watched_seconds,
        )
        for row in history_rows
    ]
    freeze_repo = StreakFreezeRepository(db)
    existing_freezes = [
        f.local_date
        for f in freeze_repo.list_in_range(
            user.id, ev_record.local_date - timedelta(days=365), ev_record.local_date
        )
    ]
    summary = compute_streaks(
        events,
        daily_goal_minutes=prefs.daily_goal_minutes,
        now_utc=now_utc,
        current_timezone=prefs.timezone,
        weekly_target_days=prefs.weekly_goal_days,
        existing_freezes=existing_freezes,
    )
    existing_set = set(existing_freezes)
    for freeze_date in summary.freeze_used_dates:
        if freeze_date not in existing_set:
            freeze_repo.add(
                StreakFreeze(
                    user_id=user.id,
                    local_date=freeze_date,
                    reason=FreezeReason.AUTO_MISSED_DAY,
                    notice_text=summary.freeze_notice,
                )
            )
    streak_row = StreakRepository(db).get_or_create(user.id)
    streak_row.current_streak = summary.current_streak
    streak_row.longest_streak = max(streak_row.longest_streak, summary.longest_streak)
    streak_row.total_learning_days = summary.total_learning_days
    streak_row.last_completed_date = (
        max(summary.completed_dates) if summary.completed_dates else None
    )
    if summary.freeze_used_dates:
        streak_row.last_freeze_used_date = max(summary.freeze_used_dates)
        streak_row.freezes_used_total = len(summary.freeze_used_dates)

    db.commit()
    db.refresh(progress)
    return {
        "accepted": True,
        "is_duplicate": False,
        "credited_seconds": result.credited_seconds,
        "capped_playback_rate": result.capped_playback_rate,
        "goal_met_today": session_row.goal_met,
        "current_streak": summary.current_streak,
        "progress": VideoWatchProgressRead.model_validate(progress).model_dump(mode="json"),
    }


@router.get("/videos/{video_id}", response_model=VideoWatchProgressRead)
def get_video_progress(
    video_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VideoWatchProgressRead:
    VideoRepository(db).get_or_raise(user.id, video_id)
    progress = VideoWatchProgressRepository(db).get_or_create(user.id, video_id)
    db.commit()
    return VideoWatchProgressRead.model_validate(progress)


@router.get("/courses/{course_id}")
def get_course_progress(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    course = CourseRepository(db).get_or_raise(user.id, course_id)
    cv_links = CourseVideoRepository(db).list_for_course(user.id, course.id)
    prog_repo = VideoWatchProgressRepository(db)
    videos_out = []
    total_watched = 0.0
    for cv in cv_links:
        p = prog_repo.get_for_video(user.id, cv.video_id)
        watched = p.unique_watched_seconds if p else 0.0
        total_watched += watched
        videos_out.append(
            {
                "video_id": str(cv.video_id),
                "unique_watched_seconds": watched,
                "coverage_pct": p.coverage_pct if p else 0.0,
                "is_completed": p.is_completed if p else False,
                "last_position_seconds": p.last_position_seconds if p else 0.0,
            }
        )
    lessons = LessonRepository(db).list_for_course(user.id, course.id)
    lessons_completed = sum(1 for ls in lessons if ls.is_completed)
    completion_pct = (
        round(min(100.0, (total_watched / course.total_duration_seconds) * 100.0), 2)
        if course.total_duration_seconds > 0
        else (round((lessons_completed / len(lessons)) * 100.0, 2) if lessons else 0.0)
    )
    return {
        "course_id": str(course.id),
        "total_duration_seconds": course.total_duration_seconds,
        "unique_watched_seconds": round(total_watched, 2),
        "completion_pct": completion_pct,
        "lessons_completed": lessons_completed,
        "lessons_total": len(lessons),
        "videos": videos_out,
    }
