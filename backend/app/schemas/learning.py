"""Notes, quizzes, quiz attempts, and AI assistant schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.enums import AssistantRole, QuestionType, QuizDifficulty
from app.schemas.common import BaseSchema, IdentifiedSchema, TimestampedSchema


class NoteCreateRequest(BaseSchema):
    course_id: UUID
    video_id: UUID | None = None
    topic_id: UUID | None = None
    lesson_id: UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    content_markdown: str = Field(min_length=1)
    key_terms: list[str] = Field(default_factory=list)
    timestamp_seconds: float | None = Field(default=None, ge=0)
    is_pinned: bool = False


class NoteUpdateRequest(BaseSchema):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    content_markdown: str | None = None
    key_terms: list[str] | None = None
    timestamp_seconds: float | None = Field(default=None, ge=0)
    is_pinned: bool | None = None


class NoteRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    video_id: UUID | None = None
    topic_id: UUID | None = None
    lesson_id: UUID | None = None
    title: str
    content_markdown: str
    key_terms: list[str] = Field(default_factory=list)
    timestamp_seconds: float | None = None
    is_ai_generated: bool
    is_pinned: bool


class QuizQuestionRead(TimestampedSchema):
    quiz_id: UUID
    order_index: int
    question_type: QuestionType
    prompt: str
    options: list[str] = Field(default_factory=list)
    correct_answer: str
    explanation: str
    evidence_quote: str | None = None
    evidence_timestamp_seconds: float | None = None


class QuizQuestionPublicRead(TimestampedSchema):
    quiz_id: UUID
    order_index: int
    question_type: QuestionType
    prompt: str
    options: list[str] = Field(default_factory=list)


class QuizRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    topic_id: UUID | None = None
    lesson_id: UUID | None = None
    title: str
    description: str | None = None
    difficulty: QuizDifficulty
    is_ai_generated: bool
    prompt_version: str | None = None
    questions: list[QuizQuestionRead] = Field(default_factory=list)


class QuizSubmitRequest(BaseSchema):
    answers: dict[str, str] = Field(default_factory=dict)


class QuizAttemptRead(IdentifiedSchema):
    user_id: UUID
    quiz_id: UUID
    answers: dict[str, str] = Field(default_factory=dict)
    correct_count: int
    total_questions: int
    score_pct: float
    completed_at: datetime


class AssistantCitationSchema(BaseSchema):
    label: str
    timestamp_seconds: float = Field(ge=0)
    quote: str | None = None
    source_type: str = "transcript"


class AssistantMessageCreateRequest(BaseSchema):
    content: str = Field(min_length=1, max_length=8000)


class AssistantMessageRead(IdentifiedSchema):
    conversation_id: UUID
    role: AssistantRole
    content: str
    citations: list[dict[str, object]] = Field(default_factory=list)
    token_usage: dict[str, int] = Field(default_factory=dict)
    created_at: datetime


class AssistantConversationCreateRequest(BaseSchema):
    course_id: UUID
    topic_id: UUID | None = None
    lesson_id: UUID | None = None
    title: str = Field(default="New conversation", max_length=240)


class AssistantConversationRead(TimestampedSchema):
    user_id: UUID
    course_id: UUID
    topic_id: UUID | None = None
    lesson_id: UUID | None = None
    title: str
    messages: list[AssistantMessageRead] = Field(default_factory=list)
