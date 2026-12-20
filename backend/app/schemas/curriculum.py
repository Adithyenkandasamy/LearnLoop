"""Curriculum schemas: topics, subtopics, and lessons."""

from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema, TimestampedSchema


class LessonRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    video_id: UUID
    topic_id: UUID
    subtopic_id: UUID | None = None
    title: str
    order_index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    part_label: str | None = None
    watch_coverage_pct: float
    is_completed: bool


class LessonUpdateRequest(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    is_completed: bool | None = None


class SubtopicRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    topic_id: UUID
    video_id: UUID
    title: str
    summary: str | None = None
    order_index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float


class TopicRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    video_id: UUID
    title: str
    summary: str | None = None
    order_index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    prerequisite_topic_ids: list[str] = Field(default_factory=list)
    key_terms: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    prompt_version: str | None = None
    is_completed: bool
    subtopics: list[SubtopicRead] = Field(default_factory=list)
    lessons: list[LessonRead] = Field(default_factory=list)


class TopicUpdateRequest(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    summary: str | None = None
    is_completed: bool | None = None
