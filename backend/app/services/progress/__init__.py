"""Watch-interval deduplication, heartbeat validation, and timezone-aware streaks."""

from app.services.progress.intervals import (
    HeartbeatEvent,
    HeartbeatValidationResult,
    WatchInterval,
    coverage_ratio,
    is_lesson_completed,
    merge_intervals,
    new_unique_credit,
    total_unique_seconds,
    validate_heartbeat,
)
from app.services.progress.streaks import (
    LearningEventRecord,
    StreakFreezeRecord,
    StreakSummary,
    compute_streaks,
    record_learning_event,
)

__all__ = [
    "HeartbeatEvent",
    "HeartbeatValidationResult",
    "LearningEventRecord",
    "StreakFreezeRecord",
    "StreakSummary",
    "WatchInterval",
    "compute_streaks",
    "coverage_ratio",
    "is_lesson_completed",
    "merge_intervals",
    "new_unique_credit",
    "record_learning_event",
    "total_unique_seconds",
    "validate_heartbeat",
]
