"""BYOK user provider credentials, AI routing preferences, and usage tracking models."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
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
from app.models.auth import User
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utcnow
from app.models.enums import CredentialType, UsageStatus, ValidationStatus


class UserProviderCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Encrypted per-user API credential for an LLM provider or YouTube Data API v3."""

    __tablename__ = "user_provider_credentials"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "credential_type",
            name="uq_user_provider_credentials_owner_provider_type",
        ),
        Index(
            "ix_user_provider_credentials_user_type_active",
            "user_id",
            "credential_type",
            "is_active",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    credential_type: Mapped[CredentialType] = mapped_column(
        Enum(CredentialType, native_enum=False, length=16),
        nullable=False,
    )
    display_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    encrypted_api_key: Mapped[str] = mapped_column(Text, nullable=False)
    key_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    encrypted_base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_url_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        Enum(ValidationStatus, native_enum=False, length=32),
        nullable=False,
        default=ValidationStatus.PENDING,
    )
    last_validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_validation_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=utcnow
    )
    last_rotation_reminder_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rotation_reminder_dismissed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="provider_credentials")
    notifications: Mapped[list["UserNotification"]] = relationship(
        back_populates="credential",
        cascade="all, delete-orphan",
    )


class UserAIConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user primary/backup LLM selection, model IDs, and fallback settings."""

    __tablename__ = "user_ai_configs"
    __table_args__ = (UniqueConstraint("user_id", name="uq_user_ai_configs_user_id"),)

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    primary_provider_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_provider_credentials.id", ondelete="SET NULL"),
        nullable=True,
    )
    backup_provider_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_provider_credentials.id", ondelete="SET NULL"),
        nullable=True,
    )
    primary_model: Mapped[str | None] = mapped_column(String(160), nullable=True)
    backup_model: Mapped[str | None] = mapped_column(String(160), nullable=True)
    fallback_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped[User] = relationship(back_populates="ai_config")


class AIUsageLog(UUIDPrimaryKeyMixin, Base):
    """Per-user provider invocation and token usage log (never stores prompts or keys)."""

    __tablename__ = "ai_usage_logs"
    __table_args__ = (
        Index("ix_ai_usage_logs_user_created", "user_id", "created_at"),
        Index("ix_ai_usage_logs_job_created", "job_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processing_jobs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(160), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[UsageStatus] = mapped_column(
        Enum(UsageStatus, native_enum=False, length=32),
        nullable=False,
    )
    used_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        index=True,
    )

    user: Mapped[User] = relationship(back_populates="usage_logs")


class UserNotification(UUIDPrimaryKeyMixin, Base):
    """Persistent user-scoped in-app notifications (e.g., 90-day API key rotation reminders)."""

    __tablename__ = "user_notifications"
    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_user_notifications_dedupe_key"),
        Index(
            "ix_user_notifications_user_dismissed_created",
            "user_id",
            "dismissed_at",
            "created_at",
        ),
        Index("ix_user_notifications_credential_id", "credential_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    credential_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_provider_credentials.id", ondelete="CASCADE"),
        nullable=True,
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(String(600), nullable=False)
    action_url: Mapped[str] = mapped_column(String(255), nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(160), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dismissed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
    )

    user: Mapped[User] = relationship(back_populates="notifications")
    credential: Mapped[UserProviderCredential | None] = relationship(
        back_populates="notifications"
    )
