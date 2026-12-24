"""Pydantic request and response schemas for BYOK credentials, AI config, and usage."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CredentialType, UsageStatus, ValidationStatus


class ProviderCatalogItem(BaseModel):
    slug: str
    display_name: str
    credential_type: CredentialType
    description: str
    default_base_url: str | None = None
    requires_base_url: bool = False
    supports_base_url_override: bool = False
    supports_model_discovery: bool = True
    supports_video_analysis: bool = False
    supports_structured_output: bool = True
    recommended_role: str | None = None
    suggested_models: list[str] = Field(default_factory=list)
    docs_url: str | None = None
    key_placeholder: str = "Paste your API key"


class ModelInfoRead(BaseModel):
    id: str
    display_name: str
    context_window: int | None = None
    supports_structured_output: bool = True
    supports_video_url: bool = False


class CredentialUpsertRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    credential_type: CredentialType
    api_key: str = Field(min_length=1, max_length=4096)
    base_url: str | None = Field(default=None, max_length=512)
    display_label: str | None = Field(default=None, max_length=120)
    is_active: bool = True


class CredentialUpdateRequest(BaseModel):
    api_key: str | None = Field(default=None, min_length=1, max_length=4096)
    base_url: str | None = Field(default=None, max_length=512)
    display_label: str | None = Field(default=None, max_length=120)
    is_active: bool | None = None


class CredentialRead(BaseModel):
    """Safe masked representation of a stored credential (never exposes raw API keys)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    credential_type: CredentialType
    display_label: str | None = None
    key_hint: str
    base_url_host: str | None = None
    is_active: bool
    validation_status: ValidationStatus
    last_validated_at: datetime | None = None
    last_validation_error: str | None = None
    last_used_at: datetime | None = None
    last_rotated_at: datetime | None = None
    last_rotation_reminder_at: datetime | None = None
    rotation_reminder_dismissed_at: datetime | None = None
    age_days: int = 0
    rotation_due: bool = False
    next_rotation_due_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UserNotificationRead(BaseModel):
    """User-scoped in-app notification (e.g., 90-day API key rotation reminder)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    credential_id: UUID | None = None
    kind: str
    provider: str | None = None
    title: str
    message: str
    action_url: str
    is_read: bool
    dismissed_at: datetime | None = None
    created_at: datetime


class CredentialTestResponse(BaseModel):
    credential: CredentialRead
    ok: bool
    status: ValidationStatus
    message: str
    error_code: str | None = None
    available_models: list[ModelInfoRead] = Field(default_factory=list)


class UserAIConfigRead(BaseModel):
    primary_provider_id: UUID | None = None
    backup_provider_id: UUID | None = None
    primary_provider: str | None = None
    backup_provider: str | None = None
    primary_model: str | None = None
    backup_model: str | None = None
    fallback_enabled: bool = True


class UserAIConfigUpdateRequest(BaseModel):
    primary_provider_id: UUID | None = None
    backup_provider_id: UUID | None = None
    primary_model: str | None = Field(default=None, max_length=160)
    backup_model: str | None = Field(default=None, max_length=160)
    fallback_enabled: bool | None = None


class BYOKSetupStatusRead(BaseModel):
    setup_complete: bool
    encryption_configured: bool
    platform_api_keys_enabled: bool = False
    youtube_configured: bool
    youtube_validated: bool
    youtube_status: ValidationStatus | None = None
    primary_configured: bool
    primary_validated: bool
    primary_provider: str | None = None
    primary_model: str | None = None
    backup_configured: bool
    backup_validated: bool
    backup_provider: str | None = None
    backup_model: str | None = None
    fallback_enabled: bool = True
    missing_steps: list[str] = Field(default_factory=list)


class UsageSummaryItem(BaseModel):
    provider: str
    model: str
    request_count: int
    input_tokens: int
    output_tokens: int
    fallback_count: int


class UsageLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID | None = None
    provider: str
    model: str
    operation: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    status: UsageStatus
    used_fallback: bool
    error_code: str | None = None
    created_at: datetime


class UsageResponse(BaseModel):
    summary: list[UsageSummaryItem]
    recent: list[UsageLogRead]
