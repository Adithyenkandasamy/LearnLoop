"""Watch progress, heartbeat intervals, daily learning sessions, streaks, and freezes."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow
from app.models.enums import FreezeReason


class WatchInterval(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "watch_intervals"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "session_id",
            "sequence_num",
            name="uq_watch_intervals_idempotent",
        ),
        CheckConstraint("start_seconds >= 0", name="start_non_negative"),
        CheckConstraint("start_seconds < end_seconds", name="start_lt_end"),
        CheckConstraint("playback_rate > 0 AND playback_rate <= 4.0", name="playback_rate_range"),
        Index("ix_watch_intervals_user_video_time", "user_id", "video_id", "recorded_at"),
        Index("ix_watch_intervals_user_local_date", "user_id", "local_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_num: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    credited_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    playback_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    event_timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )


class VideoWatchProgress(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "video_watch_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", name="uq_video_watch_progress_user_video"),
        CheckConstraint("last_position_seconds >= 0", name="pos_non_negative"),
        CheckConstraint("unique_watched_seconds >= 0", name="unique_non_negative"),
        CheckConstraint("coverage_pct >= 0 AND coverage_pct <= 100", name="coverage_range"),
        Index("ix_video_watch_progress_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    last_position_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unique_watched_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    merged_intervals: Mapped[list[list[float]]] = mapped_column(
        JSONType, nullable=False, default=list
    )
    coverage_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_watched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DailyLearningSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "daily_learning_sessions"
    __table_args__ = (
        UniqueConstraint("user_id", "local_date", name="uq_daily_learning_sessions_user_date"),
        CheckConstraint("unique_watched_seconds >= 0", name="watched_non_negative"),
        CheckConstraint("goal_minutes >= 1", name="goal_positive"),
        Index("ix_daily_learning_sessions_user_date", "user_id", "local_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    timezone_at_event: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    unique_watched_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    goal_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    goal_met: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    lessons_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quizzes_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    freeze_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Streak(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "streaks"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_streaks_user_id"),
        CheckConstraint("current_streak >= 0", name="current_non_negative"),
        CheckConstraint("longest_streak >= 0", name="longest_non_negative"),
        CheckConstraint("total_learning_days >= 0", name="total_non_negative"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    current_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    longest_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_learning_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_freeze_used_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    freezes_used_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class StreakFreeze(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "streak_freezes"
    __table_args__ = (
        UniqueConstraint("user_id", "local_date", name="uq_streak_freezes_user_date"),
        Index("ix_streak_freezes_user_date", "user_id", "local_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[FreezeReason] = mapped_column(
        Enum(FreezeReason, native_enum=False, length=32),
        nullable=False,
        default=FreezeReason.AUTO_MISSED_DAY,
    )
    notice_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )
