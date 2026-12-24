"""Domain string enums used across models and schemas."""

from enum import StrEnum


class ThemePreference(StrEnum):
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class CourseSourceType(StrEnum):
    VIDEO = "video"
    PLAYLIST = "playlist"


class CourseStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    NEEDS_TRANSCRIPT = "needs_transcript"
    FAILED = "failed"
    ARCHIVED = "archived"


class TranscriptSource(StrEnum):
    OFFICIAL_API = "official_api"
    UPLOAD_SRT = "upload_srt"
    UPLOAD_VTT = "upload_vtt"
    UPLOAD_TEXT = "upload_text"
    MANUAL_PASTE = "manual_paste"
    UNOFFICIAL = "unofficial"


class ScheduleStatus(StrEnum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    COMPLETED = "completed"


class ScheduleDayStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class ScheduleItemType(StrEnum):
    TOPIC = "topic"
    SUBTOPIC_PART = "subtopic_part"
    LESSON = "lesson"
    REVIEW = "review"


class JobStage(StrEnum):
    QUEUED = "queued"
    FETCHING_METADATA = "fetching_metadata"
    FETCHING_TRANSCRIPT = "fetching_transcript"
    SEGMENTING = "segmenting"
    OUTLINING = "outlining"
    RECONCILING = "reconciling"
    VALIDATING = "validating"
    GENERATING_NOTES = "generating_notes"
    GENERATING_QUIZZES = "generating_quizzes"
    SCHEDULING = "scheduling"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class QuizDifficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuestionType(StrEnum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"


class AssistantRole(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class FreezeReason(StrEnum):
    AUTO_MISSED_DAY = "auto_missed_day"
    MANUAL = "manual"


class CredentialType(StrEnum):
    LLM = "llm"
    YOUTUBE = "youtube"


class ValidationStatus(StrEnum):
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"
    QUOTA_EXCEEDED = "quota_exceeded"
    API_NOT_ENABLED = "api_not_enabled"
    ERROR = "error"


class UsageStatus(StrEnum):
    SUCCESS = "success"
    ERROR = "error"
    RATE_LIMITED = "rate_limited"
    AUTH_FAILED = "auth_failed"
