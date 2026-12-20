"""Auth, user profile, and preferences schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.models.enums import ThemePreference
from app.schemas.common import BaseSchema, TimestampedSchema


class SignupRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", max_length=64)


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseSchema):
    email: EmailStr


class ResetPasswordRequest(BaseSchema):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseSchema):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserPreferencesRead(TimestampedSchema):
    user_id: UUID
    timezone: str
    daily_goal_minutes: int
    weekly_goal_days: int
    schedule_tolerance_pct: int
    preferred_study_days: list[int]
    theme: ThemePreference
    playback_rate_default: int
    auto_generate_notes: bool
    auto_generate_quizzes: bool
    reminder_enabled: bool
    reminder_time_local: str | None = None


class UserPreferencesUpdate(BaseSchema):
    timezone: str | None = Field(default=None, max_length=64)
    daily_goal_minutes: int | None = Field(default=None, ge=5, le=600)
    weekly_goal_days: int | None = Field(default=None, ge=1, le=7)
    schedule_tolerance_pct: int | None = Field(default=None, ge=0, le=100)
    preferred_study_days: list[int] | None = None
    theme: ThemePreference | None = None
    playback_rate_default: int | None = Field(default=None, ge=25, le=400)
    auto_generate_notes: bool | None = None
    auto_generate_quizzes: bool | None = None
    reminder_enabled: bool | None = None
    reminder_time_local: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class UserRead(TimestampedSchema):
    email: EmailStr
    display_name: str
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None = None
    preferences: UserPreferencesRead | None = None


class ProfileUpdateRequest(BaseSchema):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)


class AuthTokenResponse(BaseSchema):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead
