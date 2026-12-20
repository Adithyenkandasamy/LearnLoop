"""Tests for watched interval merging, heartbeat validation, and timezone-aware streaks."""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.services.progress import (
    HeartbeatEvent,
    WatchInterval,
    compute_streaks,
    is_lesson_completed,
    merge_intervals,
    new_unique_credit,
    record_learning_event,
    total_unique_seconds,
    validate_heartbeat,
)


def test_interval_merge_and_rewatch_zero_credit() -> None:
    intervals = [
        WatchInterval(0, 30),
        WatchInterval(20, 60),
        WatchInterval(60, 90),
        WatchInterval(120, 150),
    ]
    merged = merge_intervals(intervals)
    assert merged == [WatchInterval(0, 90), WatchInterval(120, 150)]
    assert total_unique_seconds(intervals) == 120.0
    assert new_unique_credit(merged, WatchInterval(10, 80)) == 0.0
    assert new_unique_credit(merged, WatchInterval(80, 130)) == 30.0


def test_heartbeat_idempotency_2x_cap_and_90_percent_threshold() -> None:
    seen: set[tuple[str, int]] = set()
    existing: list[WatchInterval] = []

    # 3x claimed rate gets capped at 2x credit: 10s wall clock -> max 20s + 1.5s tol.
    spoof = HeartbeatEvent(
        session_id="s1",
        seq=1,
        start_seconds=0.0,
        end_seconds=30.0,
        wall_clock_seconds=10.0,
        playback_rate=3.0,
        lesson_duration_seconds=100.0,
    )
    res_spoof = validate_heartbeat(spoof, existing, seen)
    assert res_spoof.accepted is False
    assert res_spoof.capped_playback_rate == 2.0
    assert res_spoof.credited_seconds == 0.0

    # Valid 2x heartbeat accepted.
    ok1 = HeartbeatEvent(
        session_id="s1",
        seq=2,
        start_seconds=0.0,
        end_seconds=20.0,
        wall_clock_seconds=10.0,
        playback_rate=3.0,
        lesson_duration_seconds=100.0,
    )
    res1 = validate_heartbeat(ok1, existing, seen)
    assert res1.accepted is True
    assert res1.capped_playback_rate == 2.0
    assert res1.credited_seconds == 20.0

    # Replay same session+seq is idempotent (0 extra credit).
    dup = validate_heartbeat(ok1, res1.merged_intervals, seen)
    assert dup.accepted is True
    assert dup.is_duplicate is True
    assert dup.credited_seconds == 0.0

    # Rewatch over [0, 20] yields 0 credit.
    rewatch = HeartbeatEvent(
        session_id="s1",
        seq=3,
        start_seconds=0.0,
        end_seconds=20.0,
        wall_clock_seconds=20.0,
        playback_rate=1.0,
        lesson_duration_seconds=100.0,
    )
    res_rw = validate_heartbeat(rewatch, res1.merged_intervals, seen)
    assert res_rw.accepted is True
    assert res_rw.credited_seconds == 0.0

    # 89.9% not completed; 90.0% completed.
    assert is_lesson_completed([WatchInterval(0, 89.9)], 100.0) is False
    assert is_lesson_completed([WatchInterval(0, 90.0)], 100.0) is True


def test_dst_spring_forward_and_fall_back_exact_local_dates() -> None:
    # America/New_York spring forward: 2026-03-08 07:00Z jumps 02:00 EST -> 03:00 EDT.
    before_spring = record_learning_event(
        datetime(2026, 3, 8, 6, 30, tzinfo=UTC), "America/New_York", 600.0
    )
    after_spring = record_learning_event(
        datetime(2026, 3, 8, 7, 30, tzinfo=UTC), "America/New_York", 600.0
    )
    assert before_spring.local_date == date(2026, 3, 8)
    assert after_spring.local_date == date(2026, 3, 8)

    # Fall back: 2026-11-01 06:00Z repeats 01:00 EDT -> 01:00 EST (still Nov 1 local).
    late_oct = record_learning_event(
        datetime(2026, 11, 1, 3, 30, tzinfo=UTC), "America/New_York", 900.0
    )
    fall_back = record_learning_event(
        datetime(2026, 11, 1, 6, 30, tzinfo=UTC), "America/New_York", 900.0
    )
    assert late_oct.local_date == date(2026, 10, 31)
    assert fall_back.local_date == date(2026, 11, 1)


def test_timezone_travel_does_not_rewrite_history() -> None:
    # Studied late evening in Tokyo (2026-05-10 16:00Z == 2026-05-11 01:00 JST,
    # whereas in New York/LA it is still 2026-05-10).
    tokyo_event = record_learning_event(
        datetime(2026, 5, 10, 16, 0, tzinfo=UTC), "Asia/Tokyo", 1800.0
    )
    assert tokyo_event.local_date == date(2026, 5, 11)

    # User flies to Los Angeles; event MUST still count for 2026-05-11.
    summary = compute_streaks(
        [tokyo_event],
        daily_goal_minutes=30,
        now_utc=datetime(2026, 5, 11, 18, 0, tzinfo=UTC),
        current_timezone="America/Los_Angeles",
    )
    assert summary.completed_dates == [date(2026, 5, 11)]
    assert summary.current_streak == 1
    assert summary.total_learning_days == 1


def test_rolling_7_day_automatic_streak_freeze() -> None:
    # Mon, Tue completed; Wed missed (auto-freeze!); Thu completed.
    events = [
        record_learning_event(datetime(2026, 4, 6, 12, 0, tzinfo=UTC), "UTC", 1800.0),
        record_learning_event(datetime(2026, 4, 7, 12, 0, tzinfo=UTC), "UTC", 1800.0),
        record_learning_event(datetime(2026, 4, 9, 12, 0, tzinfo=UTC), "UTC", 1800.0),
    ]
    summary = compute_streaks(
        events,
        daily_goal_minutes=30,
        now_utc=datetime(2026, 4, 9, 18, 0, tzinfo=UTC),
        current_timezone="UTC",
        weekly_target_days=3,
    )
    assert summary.freeze_used_dates == [date(2026, 4, 8)]
    assert summary.current_streak == 4
    assert summary.total_learning_days == 3  # freeze does NOT add to real learning days
    assert summary.freeze_available is False
    assert summary.freeze_notice is not None
    assert summary.weekly_target_met is True

    # A second miss on Sat (within 7 days of Wed freeze) must NOT get another freeze.
    events_plus_sun = [
        *events,
        record_learning_event(datetime(2026, 4, 10, 12, 0, tzinfo=UTC), "UTC", 1800.0),
        record_learning_event(datetime(2026, 4, 12, 12, 0, tzinfo=UTC), "UTC", 1800.0),
    ]
    summary2 = compute_streaks(
        events_plus_sun,
        daily_goal_minutes=30,
        now_utc=datetime(2026, 4, 12, 18, 0, tzinfo=UTC),
        current_timezone="UTC",
        existing_freezes=[date(2026, 4, 8)],
    )
    assert summary2.freeze_used_dates == [date(2026, 4, 8)]
    assert summary2.current_streak == 1  # broken on Sat Apr 11
    assert summary2.longest_streak == 5  # Apr 6..Apr 10
