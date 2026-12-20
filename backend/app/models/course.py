"""Course, playlist, video, and transcript models."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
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
from app.models.enums import CourseSourceType, CourseStatus, TranscriptSource


class Playlist(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "playlists"
    __table_args__ = (
        UniqueConstraint("user_id", "youtube_playlist_id", name="uq_playlists_user_yt_id"),
        Index("ix_playlists_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    youtube_playlist_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    video_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "courses"
    __table_args__ = (
        Index("ix_courses_user_status_created", "user_id", "status", "created_at"),
        CheckConstraint("total_duration_seconds >= 0", name="duration_non_negative"),
        CheckConstraint(
            "daily_target_minutes >= 5 AND daily_target_minutes <= 600",
            name="target_range",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    playlist_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("playlists.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_type: Mapped[CourseSourceType] = mapped_column(
        Enum(CourseSourceType, native_enum=False, length=32),
        nullable=False,
        default=CourseSourceType.VIDEO,
    )
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    channel_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[CourseStatus] = mapped_column(
        Enum(CourseStatus, native_enum=False, length=32),
        nullable=False,
        default=CourseStatus.PENDING,
    )
    total_duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    daily_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    course_videos: Mapped[list["CourseVideo"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="CourseVideo.position",
    )


class Video(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "videos"
    __table_args__ = (
        UniqueConstraint("user_id", "youtube_video_id", name="uq_videos_user_yt_id"),
        CheckConstraint("duration_seconds >= 0", name="duration_non_negative"),
        Index("ix_videos_user_yt_id", "user_id", "youtube_video_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    youtube_video_id: Mapped[str] = mapped_column(String(32), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    chapters: Mapped[list[dict[str, object]]] = mapped_column(
        JSONType, nullable=False, default=list
    )
    metadata_extra: Mapped[dict[str, object]] = mapped_column(
        JSONType, nullable=False, default=dict
    )

    transcripts: Mapped[list["Transcript"]] = relationship(
        back_populates="video",
        cascade="all, delete-orphan",
    )


class CourseVideo(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "course_videos"
    __table_args__ = (
        UniqueConstraint("course_id", "video_id", name="uq_course_videos_course_video"),
        UniqueConstraint("course_id", "position", name="uq_course_videos_course_position"),
        CheckConstraint("position >= 0", name="position_non_negative"),
        Index("ix_course_videos_user_course", "user_id", "course_id"),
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
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    course: Mapped[Course] = relationship(back_populates="course_videos")
    video: Mapped[Video] = relationship()


class Transcript(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "transcripts"
    __table_args__ = (
        UniqueConstraint("video_id", "content_hash", name="uq_transcripts_video_hash"),
        Index("ix_transcripts_user_video", "user_id", "video_id"),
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
    source: Mapped[TranscriptSource] = mapped_column(
        Enum(TranscriptSource, native_enum=False, length=32),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    has_timestamps: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    segments: Mapped[list[dict[str, object]]] = mapped_column(
        JSONType, nullable=False, default=list
    )
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    video: Mapped[Video] = relationship(back_populates="transcripts")
