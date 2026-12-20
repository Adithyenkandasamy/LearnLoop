"""Study schedule and background processing job models."""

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
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    JobStage,
    JobStatus,
    ScheduleDayStatus,
    ScheduleItemType,
    ScheduleStatus,
)


class StudySchedule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "study_schedules"
    __table_args__ = (
        UniqueConstraint("course_id", "version", name="uq_study_schedules_course_version"),
        CheckConstraint(
            "target_daily_minutes >= 5 AND target_daily_minutes <= 600",
            name="target_range",
        ),
        CheckConstraint("tolerance_pct >= 0 AND tolerance_pct <= 100", name="tol_range"),
        Index("ix_study_schedules_user_course_status", "user_id", "course_id", "status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[ScheduleStatus] = mapped_column(
        Enum(ScheduleStatus, native_enum=False, length=32),
        nullable=False,
        default=ScheduleStatus.ACTIVE,
    )
    target_daily_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    tolerance_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    total_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    algorithm_version: Mapped[str] = mapped_column(String(32), nullable=False, default="dp-v1")

    days: Mapped[list["ScheduleDay"]] = relationship(
        back_populates="schedule",
        cascade="all, delete-orphan",
        order_by="ScheduleDay.day_number",
    )


class ScheduleDay(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "schedule_days"
    __table_args__ = (
        UniqueConstraint("schedule_id", "day_number", name="uq_schedule_days_schedule_day"),
        CheckConstraint("day_number >= 1", name="day_number_positive"),
        CheckConstraint("total_duration_seconds >= 0", name="duration_non_negative"),
        Index("ix_schedule_days_user_scheduled_date", "user_id", "scheduled_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    total_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_overflow: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overflow_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ScheduleDayStatus] = mapped_column(
        Enum(ScheduleDayStatus, native_enum=False, length=32),
        nullable=False,
        default=ScheduleDayStatus.PENDING,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    schedule: Mapped[StudySchedule] = relationship(back_populates="days")
    items: Mapped[list["ScheduleDayItem"]] = relationship(
        back_populates="schedule_day",
        cascade="all, delete-orphan",
        order_by="ScheduleDayItem.order_index",
    )


class ScheduleDayItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "schedule_day_items"
    __table_args__ = (
        UniqueConstraint("schedule_day_id", "order_index", name="uq_schedule_day_items_day_order"),
        CheckConstraint("order_index >= 0", name="order_non_negative"),
        CheckConstraint("start_seconds >= 0", name="start_non_negative"),
        CheckConstraint("start_seconds < end_seconds", name="start_lt_end"),
        Index("ix_schedule_day_items_user_day", "user_id", "schedule_day_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schedule_day_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("schedule_days.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subtopic_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subtopics.id", ondelete="SET NULL"),
        nullable=True,
    )
    lesson_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    item_type: Mapped[ScheduleItemType] = mapped_column(
        Enum(ScheduleItemType, native_enum=False, length=32),
        nullable=False,
        default=ScheduleItemType.TOPIC,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    part_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    schedule_day: Mapped[ScheduleDay] = relationship(back_populates="items")


class ProcessingJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="progress_range"),
        Index("ix_processing_jobs_user_status", "user_id", "status", "created_at"),
        Index("ix_processing_jobs_course_created", "course_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stage: Mapped[JobStage] = mapped_column(
        Enum(JobStage, native_enum=False, length=32),
        nullable=False,
        default=JobStage.QUEUED,
    )
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=32),
        nullable=False,
        default=JobStatus.QUEUED,
    )
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    checkpoint_data: Mapped[dict[str, object]] = mapped_column(
        JSONType, nullable=False, default=dict
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
