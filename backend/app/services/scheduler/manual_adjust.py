"""Manual schedule adjustment helpers (move whole topics, reset, recompute)."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta

from app.services.scheduler.dp_scheduler import next_study_date, schedule_topics
from app.services.scheduler.types import (
    ScheduleConfig,
    ScheduledDay,
    ScheduledItem,
    SchedulePlan,
    TopicSpec,
)


class ScheduleAdjustmentError(ValueError):
    """Raised when a requested manual schedule edit violates locked state."""


def _refresh_day(day: ScheduledDay, config: ScheduleConfig) -> None:
    day.total_seconds = sum(i.duration_seconds for i in day.items)
    day.target_seconds = config.target_seconds
    day.overflow_seconds = max(0, day.total_seconds - config.target_seconds)
    if day.overflow_seconds > 0 and "overflow_tolerance" not in day.reason_codes:
        day.reason_codes.append("overflow_tolerance")
    elif day.overflow_seconds == 0 and "overflow_tolerance" in day.reason_codes:
        day.reason_codes.remove("overflow_tolerance")


def _renumber_days(days: list[ScheduledDay]) -> list[ScheduledDay]:
    for idx, day in enumerate(days, start=1):
        day.day_number = idx
    return days


def move_topic_to_day(
    plan: SchedulePlan,
    topic_id: str,
    target_day_number: int,
) -> SchedulePlan:
    """Move ALL parts of a topic together to target_day_number (whole-topic move)."""
    updated = deepcopy(plan)
    target_day = next((d for d in updated.days if d.day_number == target_day_number), None)
    if target_day is None:
        raise ScheduleAdjustmentError(f"Day {target_day_number} does not exist.")
    if target_day.is_completed:
        raise ScheduleAdjustmentError(f"Cannot move topic into completed Day {target_day_number}.")

    moved_items: list[ScheduledItem] = []
    source_days: list[ScheduledDay] = []
    for day in updated.days:
        matching = [i for i in day.items if i.topic_id == topic_id]
        if not matching:
            continue
        if day.is_completed or any(i.is_completed for i in matching):
            raise ScheduleAdjustmentError(
                f"Topic '{topic_id}' is already completed and cannot be moved."
            )
        moved_items.extend(matching)
        day.items = [i for i in day.items if i.topic_id != topic_id]
        source_days.append(day)

    if not moved_items:
        raise ScheduleAdjustmentError(f"Topic '{topic_id}' not found in schedule.")

    moved_items.sort(key=lambda i: (i.start_seconds, i.end_seconds))
    for item in moved_items:
        item.is_manual = True
        if "manual_move" not in item.reason_codes:
            item.reason_codes.append("manual_move")

    target_day.items.extend(moved_items)
    target_day.items.sort(key=lambda i: (i.start_seconds, i.end_seconds))
    if "manual_move" not in target_day.reason_codes:
        target_day.reason_codes.append("manual_move")
    _refresh_day(target_day, updated.config)
    target_day.explanation = (
        f"Day {target_day.day_number}: {round(target_day.total_seconds / 60)} min "
        "(updated by manual topic move)."
    )

    for src in source_days:
        if src.day_number != target_day.day_number:
            _refresh_day(src, updated.config)

    updated.days = _renumber_days([d for d in updated.days if d.items or d.is_completed])
    return updated


def recompute_uncompleted_days(
    plan: SchedulePlan,
    all_topics: list[TopicSpec],
    *,
    config: ScheduleConfig | None = None,
) -> SchedulePlan:
    """Keep completed days untouched and reschedule ONLY remaining topics."""
    cfg = config or plan.config
    locked_days = [deepcopy(d) for d in plan.days if d.is_completed]
    completed_topic_ids: set[str] = set()
    for day in locked_days:
        if "completed_locked" not in day.reason_codes:
            day.reason_codes.append("completed_locked")
        for item in day.items:
            completed_topic_ids.add(item.topic_id)
            if "completed_locked" not in item.reason_codes:
                item.reason_codes.append("completed_locked")

    remaining_topics = [t for t in all_topics if t.id not in completed_topic_ids]

    next_date = cfg.start_date
    if locked_days and locked_days[-1].study_date is not None:
        next_date = next_study_date(
            locked_days[-1].study_date + timedelta(days=0),
            cfg.study_weekdays,
            include_current=False,
        )

    sub_cfg = ScheduleConfig(
        target_minutes=cfg.target_minutes,
        overflow_tolerance=cfg.overflow_tolerance,
        split_threshold_ratio=cfg.split_threshold_ratio,
        min_part_minutes=cfg.min_part_minutes,
        short_topic_minutes=cfg.short_topic_minutes,
        rebalance_final_days=cfg.rebalance_final_days,
        start_date=next_date,
        study_weekdays=cfg.study_weekdays,
    )
    recomputed = schedule_topics(remaining_topics, sub_cfg)
    combined_days = _renumber_days(locked_days + recomputed.days)
    total_seconds = sum(d.total_seconds for d in combined_days)

    return SchedulePlan(
        days=combined_days,
        config=cfg,
        total_seconds=total_seconds,
    )


def reset_schedule(
    all_topics: list[TopicSpec],
    config: ScheduleConfig | None = None,
) -> SchedulePlan:
    """Discard manual adjustments and compute a fresh deterministic DP schedule."""
    return schedule_topics(all_topics, config)
