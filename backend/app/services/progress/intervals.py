"""Unique watched interval merging and anti-spoofing heartbeat validator."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class WatchInterval:
    start_seconds: float
    end_seconds: float

    def __post_init__(self) -> None:
        if self.start_seconds < 0:
            raise ValueError("start_seconds must be >= 0.")
        if self.end_seconds <= self.start_seconds:
            raise ValueError("end_seconds must be > start_seconds.")

    @property
    def duration_seconds(self) -> float:
        return self.end_seconds - self.start_seconds


def merge_intervals(intervals: Sequence[WatchInterval]) -> list[WatchInterval]:
    """Merge overlapping or touching watch intervals into sorted disjoint ranges."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda i: (i.start_seconds, i.end_seconds))
    merged: list[WatchInterval] = [ordered[0]]
    for current in ordered[1:]:
        last = merged[-1]
        if current.start_seconds <= last.end_seconds:
            if current.end_seconds > last.end_seconds:
                merged[-1] = WatchInterval(last.start_seconds, current.end_seconds)
        else:
            merged.append(current)
    return merged


def total_unique_seconds(intervals: Sequence[WatchInterval]) -> float:
    """Return total unique seconds watched across merged intervals."""
    return sum(i.duration_seconds for i in merge_intervals(intervals))


def new_unique_credit(
    existing: Sequence[WatchInterval],
    candidate: WatchInterval,
) -> float:
    """Compute newly covered unique seconds (pure rewatch yields 0.0)."""
    before = total_unique_seconds(existing)
    after = total_unique_seconds([*existing, candidate])
    return round(max(0.0, after - before), 6)


def coverage_ratio(
    intervals: Sequence[WatchInterval],
    lesson_duration_seconds: float,
) -> float:
    """Return fraction [0.0, 1.0] of the lesson uniquely watched."""
    if lesson_duration_seconds <= 0:
        return 0.0
    unique = total_unique_seconds(intervals)
    return min(1.0, unique / lesson_duration_seconds)


def is_lesson_completed(
    intervals: Sequence[WatchInterval],
    lesson_duration_seconds: float,
    *,
    threshold: float = 0.90,
) -> bool:
    """Return True when unique watched coverage reaches the threshold (default 90%)."""
    if lesson_duration_seconds <= 0:
        return False
    return coverage_ratio(intervals, lesson_duration_seconds) >= threshold - 1e-9


@dataclass(frozen=True, slots=True)
class HeartbeatEvent:
    session_id: str
    seq: int
    start_seconds: float
    end_seconds: float
    wall_clock_seconds: float
    playback_rate: float = 1.0
    lesson_duration_seconds: float | None = None
    recorded_at_utc: datetime | None = None


@dataclass(frozen=True, slots=True)
class HeartbeatValidationResult:
    accepted: bool
    is_duplicate: bool
    rejection_reason: str | None
    effective_interval: WatchInterval | None
    credited_seconds: float
    capped_playback_rate: float
    merged_intervals: list[WatchInterval]
    coverage_ratio: float | None
    lesson_completed: bool


def validate_heartbeat(
    event: HeartbeatEvent,
    existing_intervals: Sequence[WatchInterval],
    seen_keys: set[tuple[str, int]],
    *,
    max_playback_rate: float = 2.0,
    tolerance_seconds: float = 1.5,
    completion_threshold: float = 0.90,
) -> HeartbeatValidationResult:
    """Validate a playback heartbeat with idempotency, 2x cap, and 0 rewatch credit."""
    current_merged = merge_intervals(existing_intervals)
    curr_cov = (
        coverage_ratio(current_merged, event.lesson_duration_seconds)
        if event.lesson_duration_seconds
        else None
    )
    curr_done = (
        is_lesson_completed(
            current_merged,
            event.lesson_duration_seconds,
            threshold=completion_threshold,
        )
        if event.lesson_duration_seconds
        else False
    )

    key = (event.session_id, event.seq)
    if key in seen_keys:
        return HeartbeatValidationResult(
            accepted=True,
            is_duplicate=True,
            rejection_reason=None,
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=min(max(event.playback_rate, 0.0), max_playback_rate),
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    if event.wall_clock_seconds <= 0:
        return HeartbeatValidationResult(
            accepted=False,
            is_duplicate=False,
            rejection_reason="wall_clock_seconds must be positive.",
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=0.0,
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    if event.playback_rate <= 0:
        return HeartbeatValidationResult(
            accepted=False,
            is_duplicate=False,
            rejection_reason="playback_rate must be positive.",
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=0.0,
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    if event.start_seconds < 0 or event.end_seconds <= event.start_seconds:
        return HeartbeatValidationResult(
            accepted=False,
            is_duplicate=False,
            rejection_reason="Invalid interval bounds: require 0 <= start < end.",
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=min(event.playback_rate, max_playback_rate),
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    capped_rate = min(event.playback_rate, max_playback_rate)
    end_clamped = event.end_seconds
    if event.lesson_duration_seconds is not None and event.lesson_duration_seconds > 0:
        end_clamped = min(end_clamped, event.lesson_duration_seconds)
    if end_clamped <= event.start_seconds:
        return HeartbeatValidationResult(
            accepted=False,
            is_duplicate=False,
            rejection_reason="Interval is beyond lesson duration.",
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=capped_rate,
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    delta = end_clamped - event.start_seconds
    max_allowed_delta = event.wall_clock_seconds * capped_rate + tolerance_seconds
    if delta > max_allowed_delta:
        return HeartbeatValidationResult(
            accepted=False,
            is_duplicate=False,
            rejection_reason=(
                f"Watched delta ({delta:.2f}s) exceeds max allowed credit "
                f"({max_allowed_delta:.2f}s at {capped_rate:.2f}x cap)."
            ),
            effective_interval=None,
            credited_seconds=0.0,
            capped_playback_rate=capped_rate,
            merged_intervals=current_merged,
            coverage_ratio=curr_cov,
            lesson_completed=curr_done,
        )

    candidate = WatchInterval(event.start_seconds, end_clamped)
    credit = new_unique_credit(current_merged, candidate)
    updated_merged = merge_intervals([*current_merged, candidate])
    seen_keys.add(key)

    new_cov = (
        coverage_ratio(updated_merged, event.lesson_duration_seconds)
        if event.lesson_duration_seconds
        else None
    )
    new_done = (
        is_lesson_completed(
            updated_merged,
            event.lesson_duration_seconds,
            threshold=completion_threshold,
        )
        if event.lesson_duration_seconds
        else False
    )

    return HeartbeatValidationResult(
        accepted=True,
        is_duplicate=False,
        rejection_reason=None,
        effective_interval=candidate,
        credited_seconds=credit,
        capped_playback_rate=capped_rate,
        merged_intervals=updated_merged,
        coverage_ratio=new_cov,
        lesson_completed=new_done,
    )
