"""Learning analytics summary schemas."""

from datetime import date
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema


class DailyMinutesPoint(BaseSchema):
    local_date: date
    watched_minutes: float
    goal_minutes: int
    goal_met: bool


class CourseProgressSummary(BaseSchema):
    course_id: UUID
    title: str
    total_duration_seconds: int
    watched_seconds: float
    completion_pct: float
    lessons_completed: int
    lessons_total: int
    average_quiz_score_pct: float | None = None


class AnalyticsSummaryRead(BaseSchema):
    total_courses: int
    active_courses: int
    completed_courses: int
    total_unique_watched_minutes: float
    total_lessons_completed: int
    total_quizzes_attempted: int
    average_quiz_score_pct: float | None = None
    current_streak: int
    longest_streak: int
    total_learning_days: int
    weekly_goal_days: int
    weekly_days_completed: int
    daily_trend: list[DailyMinutesPoint] = Field(default_factory=list)
    courses: list[CourseProgressSummary] = Field(default_factory=list)
