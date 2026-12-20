"""Curriculum decomposition models: topics, subtopics, and lessons."""

from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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


class Topic(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("course_id", "order_index", name="uq_topics_course_order"),
        CheckConstraint("start_seconds >= 0", name="start_non_negative"),
        CheckConstraint("start_seconds < end_seconds", name="start_lt_end"),
        CheckConstraint("order_index >= 0", name="order_non_negative"),
        Index("ix_topics_user_course_order", "user_id", "course_id", "order_index"),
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
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    prerequisite_topic_ids: Mapped[list[str]] = mapped_column(
        JSONType, nullable=False, default=list
    )
    key_terms: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    learning_objectives: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    subtopics: Mapped[list["Subtopic"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="Subtopic.order_index",
    )
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="Lesson.order_index",
    )


class Subtopic(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "subtopics"
    __table_args__ = (
        UniqueConstraint("topic_id", "order_index", name="uq_subtopics_topic_order"),
        CheckConstraint("start_seconds >= 0", name="start_non_negative"),
        CheckConstraint("start_seconds < end_seconds", name="start_lt_end"),
        CheckConstraint("order_index >= 0", name="order_non_negative"),
        Index("ix_subtopics_user_topic", "user_id", "topic_id"),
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
    topic_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)

    topic: Mapped[Topic] = relationship(back_populates="subtopics")
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="subtopic",
        cascade="all, delete-orphan",
    )


class Lesson(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "lessons"
    __table_args__ = (
        UniqueConstraint("course_id", "order_index", name="uq_lessons_course_order"),
        CheckConstraint("start_seconds >= 0", name="start_non_negative"),
        CheckConstraint("start_seconds < end_seconds", name="start_lt_end"),
        CheckConstraint("order_index >= 0", name="order_non_negative"),
        CheckConstraint(
            "watch_coverage_pct >= 0 AND watch_coverage_pct <= 100",
            name="coverage_range",
        ),
        Index("ix_lessons_user_course_order", "user_id", "course_id", "order_index"),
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
    video_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("videos.id", ondelete="CASCADE"),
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
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    part_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    watch_coverage_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    topic: Mapped[Topic] = relationship(back_populates="lessons")
    subtopic: Mapped[Subtopic | None] = relationship(back_populates="lessons")
