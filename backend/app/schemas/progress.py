"""Watch progress, heartbeat, daily session, streak, and freeze schemas."""

from datetime import date, datetime
from uuid import UUID

from pydantic import Field, model_validator

from app.models.enums import FreezeReason
from app.schemas.common import BaseSchema, IdentifiedSchema, TimestampedSchema


class WatchHeartbeatRequest(BaseSchema):
    video_id: UUID
    lesson_id: UUID | None = None
    session_id: str = Field(min_length=1, max_length=64)
    sequence_num: int = Field(ge=0)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    playback_rate: float = Field(default=1.0, gt=0, le=4.0)
    wall_clock_seconds: float = Field(default=0.0, ge=0)
    event_timezone: str = Field(default="UTC", max_length=64)

    @model_validator(mode="after")
    def validate_bounds(self) -> "WatchHeartbeatRequest":
        if self.end_seconds <= self.start_seconds:
            raise ValueError("end_seconds must be greater than start_seconds")
        return self


class WatchIntervalRead(IdentifiedSchema):
    user_id: UUID
    video_id: UUID
    lesson_id: UUID | None = None
    session_id: str
    sequence_num: int
    start_seconds: float
    end_seconds: float
    credited_seconds: float
    playback_rate: float
    event_timezone: str
    local_date: date
    recorded_at: datetime


class VideoWatchProgressRead(TimestampedSchema):
    user_id: UUID
    video_id: UUID
    last_position_seconds: float
    unique_watched_seconds: float
    merged_intervals: list[list[float]] = Field(default_factory=list)
    coverage_pct: float
    is_completed: bool
    last_watched_at: datetime | None = None


class DailyLearningSessionRead(TimestampedSchema):
    user_id: UUID
    local_date: date
    timezone_at_event: str
    unique_watched_seconds: float
    goal_minutes: int
    goal_met: bool
    lessons_completed: int
    quizzes_completed: int
    freeze_used: bool


class StreakFreezeRead(IdentifiedSchema):
    user_id: UUID
    local_date: date
    reason: FreezeReason
    notice_text: str | None = None
    created_at: datetime


class StreakSummaryRead(BaseSchema):
    current_streak: int
    longest_streak: int
    total_learning_days: int
    today_local_date: date
    today_watched_minutes: float
    daily_goal_minutes: int
    today_goal_met: bool
    weekly_days_completed: int
    weekly_goal_days: int
    last_completed_date: date | None = None
    freeze_available: bool
    recent_freezes: list[StreakFreezeRead] = Field(default_factory=list)
    heatmap_days: list[DailyLearningSessionRead] = Field(default_factory=list)
