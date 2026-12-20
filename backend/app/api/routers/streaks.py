"""Streak summary, heatmap, weekly calendar, freeze notices, and daily goal ring routes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.auth import User
from app.repositories.auth import UserPreferencesRepository
from app.repositories.progress import DailyLearningSessionRepository, StreakFreezeRepository
from app.schemas.progress import DailyLearningSessionRead, StreakFreezeRead
from app.services.progress.streaks import LearningEventRecord, compute_streaks

router = APIRouter(prefix="/streaks", tags=["streaks"])


@router.get("/summary")
def get_streak_summary(
    heatmap_days: int = Query(default=90, ge=7, le=365),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return timezone-aware streak summary, heatmap days, weekly calendar, and freeze notice."""
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    now_utc = datetime.now(UTC)
    tz = ZoneInfo(prefs.timezone)
    today_local = now_utc.astimezone(tz).date()
    start_date = today_local - timedelta(days=heatmap_days - 1)

    sess_repo = DailyLearningSessionRepository(db)
    sessions = sess_repo.list_in_range(user.id, today_local - timedelta(days=365), today_local)
    heatmap_sessions = [s for s in sessions if s.local_date >= start_date]
    freeze_rows = StreakFreezeRepository(db).list_in_range(
        user.id, today_local - timedelta(days=365), today_local
    )

    events = [
        LearningEventRecord(
            utc_timestamp=now_utc,
            local_date=s.local_date,
            timezone_name=s.timezone_at_event,
            unique_watched_seconds=s.unique_watched_seconds,
        )
        for s in sessions
    ]
    summary = compute_streaks(
        events,
        daily_goal_minutes=prefs.daily_goal_minutes,
        now_utc=now_utc,
        current_timezone=prefs.timezone,
        weekly_target_days=prefs.weekly_goal_days,
        existing_freezes=[f.local_date for f in freeze_rows],
    )

    by_date = {s.local_date: s for s in sessions}
    week_start = today_local - timedelta(days=today_local.weekday())
    weekly_calendar = []
    for offset in range(7):
        d = week_start + timedelta(days=offset)
        row = by_date.get(d)
        weekly_calendar.append(
            {
                "local_date": d.isoformat(),
                "weekday": d.weekday(),
                "watched_minutes": round(row.unique_watched_seconds / 60.0, 2) if row else 0.0,
                "goal_met": d in set(summary.completed_dates),
                "frozen": d in set(summary.freeze_used_dates),
                "is_today": d == today_local,
            }
        )

    goal_pct = (
        round(min(100.0, (summary.today_watched_minutes / summary.today_goal_minutes) * 100.0), 1)
        if summary.today_goal_minutes > 0
        else 0.0
    )

    return {
        "current_streak": summary.current_streak,
        "longest_streak": summary.longest_streak,
        "total_learning_days": summary.total_learning_days,
        "today_local_date": summary.today_local_date.isoformat(),
        "today_watched_minutes": summary.today_watched_minutes,
        "daily_goal_minutes": summary.today_goal_minutes,
        "daily_goal_progress_pct": goal_pct,
        "today_goal_met": summary.today_completed,
        "weekly_days_completed": summary.weekly_completed_days,
        "weekly_goal_days": summary.weekly_target_days,
        "weekly_target_met": summary.weekly_target_met,
        "last_completed_date": max(summary.completed_dates).isoformat()
        if summary.completed_dates
        else None,
        "freeze_available": summary.freeze_available,
        "freeze_notice": summary.freeze_notice,
        "recent_freezes": [
            StreakFreezeRead.model_validate(f).model_dump(mode="json") for f in freeze_rows[-10:]
        ],
        "weekly_calendar": weekly_calendar,
        "heatmap_days": [
            DailyLearningSessionRead.model_validate(s).model_dump(mode="json")
            for s in heatmap_sessions
        ],
    }
