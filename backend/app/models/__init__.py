"""Re-export all SQLAlchemy models and domain enums for Alembic & app imports."""

from app.models.auth import PasswordResetToken, RefreshToken, User, UserPreferences
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.course import Course, CourseVideo, Playlist, Transcript, Video
from app.models.curriculum import Lesson, Subtopic, Topic
from app.models.enums import (
    AssistantRole,
    CourseSourceType,
    CourseStatus,
    FreezeReason,
    JobStage,
    JobStatus,
    QuestionType,
    QuizDifficulty,
    ScheduleDayStatus,
    ScheduleItemType,
    ScheduleStatus,
    ThemePreference,
    TranscriptSource,
)
from app.models.learning import (
    AssistantConversation,
    AssistantMessage,
    Note,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from app.models.progress import (
    DailyLearningSession,
    Streak,
    StreakFreeze,
    VideoWatchProgress,
    WatchInterval,
)
from app.models.schedule import (
    ProcessingJob,
    ScheduleDay,
    ScheduleDayItem,
    StudySchedule,
)

__all__ = [
    "AssistantConversation",
    "AssistantMessage",
    "AssistantRole",
    "Course",
    "CourseSourceType",
    "CourseStatus",
    "CourseVideo",
    "DailyLearningSession",
    "FreezeReason",
    "JSONType",
    "JobStage",
    "JobStatus",
    "Lesson",
    "Note",
    "PasswordResetToken",
    "Playlist",
    "ProcessingJob",
    "QuestionType",
    "Quiz",
    "QuizAttempt",
    "QuizDifficulty",
    "QuizQuestion",
    "RefreshToken",
    "ScheduleDay",
    "ScheduleDayItem",
    "ScheduleDayStatus",
    "ScheduleItemType",
    "ScheduleStatus",
    "Streak",
    "StreakFreeze",
    "StudySchedule",
    "Subtopic",
    "ThemePreference",
    "TimestampMixin",
    "Topic",
    "Transcript",
    "TranscriptSource",
    "UUIDPrimaryKeyMixin",
    "User",
    "UserPreferences",
    "Video",
    "VideoWatchProgress",
    "WatchInterval",
]
