"""IANA timezone-aware streak engine with rolling 7-day automatic freeze."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo


@dataclass(frozen=True, slots=True)
class LearningEventRecord:
    """Stores BOTH UTC timestamp and immutable local_date computed at event time."""

    utc_timestamp: datetime
    local_date: date
    timezone_name: str
    unique_watched_seconds: float


@dataclass(frozen=True, slots=True)
class StreakFreezeRecord:
    local_date: date
    reason: str = "automatic_rolling_7_day_freeze"


@dataclass(frozen=True, slots=True)
class StreakSummary:
    current_streak: int
    longest_streak: int
    total_learning_days: int
    today_local_date: date
    today_watched_minutes: float
    today_goal_minutes: int
    today_completed: bool
    weekly_target_days: int
    weekly_completed_days: int
    weekly_target_met: bool
    freeze_used_dates: list[date] = field(default_factory=list)
    freeze_available: bool = True
    freeze_notice: str | None = None
    completed_dates: list[date] = field(default_factory=list)
    active_day_statuses: dict[date, Literal["completed", "frozen"]] = field(default_factory=dict)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def record_learning_event(
    utc_timestamp: datetime,
    timezone_name: str,
    unique_watched_seconds: float,
) -> LearningEventRecord:
    """Snapshot local_date in the user's IANA timezone at the time of learning."""
    if unique_watched_seconds < 0:
        raise ValueError("unique_watched_seconds must be >= 0.")
    utc_dt = _ensure_utc(utc_timestamp)
    tz = ZoneInfo(timezone_name)
    local_dt = utc_dt.astimezone(tz)
    return LearningEventRecord(
        utc_timestamp=utc_dt,
        local_date=local_dt.date(),
        timezone_name=timezone_name,
        unique_watched_seconds=unique_watched_seconds,
    )


def _can_use_freeze(
    day: date,
    used_freezes: set[date],
    window_days: int,
) -> bool:
    """Allow at most 1 freeze within any rolling window of `window_days` days."""
    return all(abs((day - existing).days) >= window_days for existing in used_freezes)


def _compute_longest_streak(
    completed: set[date],
    frozen: set[date],
) -> int:
    active = sorted(completed | frozen)
    if not active:
        return 0
    longest = 0
    run = 0
    prev: date | None = None
    for d in active:
        if prev is not None and (d - prev).days == 1:
            run += 1
        else:
            run = 1
        # Only count streaks that contain at least one real completed day.
        if run > longest:
            longest = run
        prev = d
    return longest


def compute_streaks(
    events: Sequence[LearningEventRecord],
    *,
    daily_goal_minutes: int,
    now_utc: datetime,
    current_timezone: str,
    weekly_target_days: int = 5,
    existing_freezes: Sequence[date] = (),
    auto_freeze_enabled: bool = True,
    freeze_window_days: int = 7,
) -> StreakSummary:
    """Compute streaks using immutable event-time local dates (travel & DST safe)."""
    if daily_goal_minutes <= 0:
        raise ValueError("daily_goal_minutes must be positive.")

    goal_seconds = daily_goal_minutes * 60.0
    tz = ZoneInfo(current_timezone)
    today_local = _ensure_utc(now_utc).astimezone(tz).date()
    yesterday_local = today_local - timedelta(days=1)

    seconds_by_date: dict[date, float] = defaultdict(float)
    for event in events:
        seconds_by_date[event.local_date] += max(0.0, event.unique_watched_seconds)

    completed_set: set[date] = {
        d for d, secs in seconds_by_date.items() if secs >= goal_seconds - 1e-9
    }
    used_freezes: set[date] = set(existing_freezes) - completed_set
    newly_frozen: list[date] = []

    today_seconds = seconds_by_date.get(today_local, 0.0)
    today_completed = today_local in completed_set

    # Walk backward from today (if done) or yesterday to preserve current streak.
    anchor: date | None = None
    if today_completed:
        anchor = today_local
    elif yesterday_local in completed_set or yesterday_local in used_freezes:
        anchor = yesterday_local
    elif auto_freeze_enabled and (
        (yesterday_local - timedelta(days=1)) in completed_set
        and _can_use_freeze(yesterday_local, used_freezes, freeze_window_days)
    ):
        used_freezes.add(yesterday_local)
        newly_frozen.append(yesterday_local)
        anchor = yesterday_local

    current_streak = 0
    if anchor is not None:
        cursor = anchor
        while True:
            if cursor in completed_set or cursor in used_freezes:
                current_streak += 1
                cursor -= timedelta(days=1)
                continue
            prev_day = cursor - timedelta(days=1)
            if (
                auto_freeze_enabled
                and prev_day in completed_set
                and _can_use_freeze(cursor, used_freezes, freeze_window_days)
            ):
                used_freezes.add(cursor)
                newly_frozen.append(cursor)
                current_streak += 1
                cursor -= timedelta(days=1)
                continue
            break

    longest_streak = _compute_longest_streak(completed_set, used_freezes)
    freeze_available = _can_use_freeze(today_local, used_freezes, freeze_window_days)

    freeze_notice: str | None = None
    if newly_frozen:
        dates_str = ", ".join(d.isoformat() for d in sorted(newly_frozen))
        freeze_notice = (
            f"Streak freeze automatically applied for {dates_str} "
            f"(1 freeze allowed per rolling {freeze_window_days} days)."
        )
    elif used_freezes:
        recent = max(used_freezes)
        if 0 <= (today_local - recent).days < freeze_window_days:
            freeze_notice = (
                f"Streak freeze used on {recent.isoformat()}. "
                f"Next freeze available after "
                f"{(recent + timedelta(days=freeze_window_days)).isoformat()}."
            )

    week_start = today_local - timedelta(days=today_local.weekday())
    weekly_completed = sum(
        1 for offset in range(7) if (week_start + timedelta(days=offset)) in completed_set
    )

    statuses: dict[date, Literal["completed", "frozen"]] = {}
    for d in sorted(used_freezes):
        statuses[d] = "frozen"
    for d in sorted(completed_set):
        statuses[d] = "completed"

    return StreakSummary(
        current_streak=current_streak,
        longest_streak=longest_streak,
        total_learning_days=len(completed_set),
        today_local_date=today_local,
        today_watched_minutes=round(today_seconds / 60.0, 2),
        today_goal_minutes=daily_goal_minutes,
        today_completed=today_completed,
        weekly_target_days=weekly_target_days,
        weekly_completed_days=weekly_completed,
        weekly_target_met=weekly_completed >= weekly_target_days,
        freeze_used_dates=sorted(used_freezes),
        freeze_available=freeze_available,
        freeze_notice=freeze_notice,
        completed_dates=sorted(completed_set),
        active_day_statuses=statuses,
    )
