"""Course, playlist, video, and transcript schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import CourseSourceType, CourseStatus, TranscriptSource
from app.schemas.common import BaseSchema, TimestampedSchema


class TranscriptSegmentSchema(BaseSchema):
    start_seconds: float | None = Field(default=None, ge=0)
    end_seconds: float | None = Field(default=None, ge=0)
    text: str


class VideoChapterSchema(BaseSchema):
    title: str
    start_seconds: float = Field(ge=0)
    end_seconds: float | None = Field(default=None, ge=0)


class PlaylistRead(TimestampedSchema):
    user_id: UUID
    youtube_playlist_id: str
    source_url: str
    title: str
    description: str | None = None
    channel_title: str | None = None
    thumbnail_url: str | None = None
    video_count: int


class VideoRead(TimestampedSchema):
    user_id: UUID
    youtube_video_id: str
    source_url: str
    title: str
    description: str | None = None
    channel_title: str | None = None
    thumbnail_url: str | None = None
    duration_seconds: int
    published_at: datetime | None = None
    chapters: list[dict[str, object]] = Field(default_factory=list)


class TranscriptRead(TimestampedSchema):
    user_id: UUID
    video_id: UUID
    source: TranscriptSource
    language: str
    has_timestamps: bool
    content_hash: str
    raw_text: str
    segments: list[dict[str, object]] = Field(default_factory=list)
    word_count: int


class TranscriptUploadRequest(BaseSchema):
    source: TranscriptSource = TranscriptSource.MANUAL_PASTE
    language: str = Field(default="en", max_length=16)
    content: str = Field(min_length=1)


class CourseCreateRequest(BaseSchema):
    source_url: str = Field(min_length=1, max_length=1024)
    daily_target_minutes: int = Field(default=45, ge=5, le=600)
    title_override: str | None = Field(default=None, max_length=300)


class CourseUpdateRequest(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    daily_target_minutes: int | None = Field(default=None, ge=5, le=600)
    status: CourseStatus | None = None


class CourseVideoRead(TimestampedSchema):
    course_id: UUID
    video_id: UUID
    position: int
    video: VideoRead | None = None


class CourseRead(TimestampedSchema):
    user_id: UUID
    playlist_id: UUID | None = None
    source_type: CourseSourceType
    source_url: str
    title: str
    description: str | None = None
    thumbnail_url: str | None = None
    channel_title: str | None = None
    status: CourseStatus
    total_duration_seconds: int
    daily_target_minutes: int
    error_message: str | None = None


class CourseDetailRead(CourseRead):
    videos: list[CourseVideoRead] = Field(default_factory=list)
