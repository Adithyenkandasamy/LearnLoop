"""User-scoped repositories for BYOK credentials, AI config, and usage logs."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.models.base import utcnow
from app.models.byok import AIUsageLog, UserAIConfig, UserNotification, UserProviderCredential
from app.models.enums import CredentialType
from app.repositories.base import UserScopedRepository


class ProviderCredentialRepository(UserScopedRepository[UserProviderCredential]):
    model = UserProviderCredential

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
        credential_type: CredentialType | None = None,
        active_only: bool = False,
    ) -> list[UserProviderCredential]:
        stmt = self._base_select(user_id)
        if credential_type is not None:
            stmt = stmt.where(UserProviderCredential.credential_type == credential_type)
        if active_only:
            stmt = stmt.where(UserProviderCredential.is_active.is_(True))
        stmt = (
            stmt.order_by(
                UserProviderCredential.credential_type.asc(),
                UserProviderCredential.provider.asc(),
            )
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_by_provider(
        self,
        user_id: UUID,
        provider: str,
        credential_type: CredentialType,
    ) -> UserProviderCredential | None:
        stmt = self._base_select(user_id).where(
            UserProviderCredential.provider == provider.strip().lower(),
            UserProviderCredential.credential_type == credential_type,
        )
        return self.db.scalar(stmt)

    def get_active_youtube(self, user_id: UUID) -> UserProviderCredential | None:
        stmt = self._base_select(user_id).where(
            UserProviderCredential.credential_type == CredentialType.YOUTUBE,
            UserProviderCredential.is_active.is_(True),
        )
        return self.db.scalar(stmt)

    def touch_last_used(
        self,
        user_id: UUID,
        credential_id: UUID,
        *,
        at: datetime | None = None,
    ) -> UserProviderCredential | None:
        """Update last_used_at for a user-owned credential without touching ciphertext."""
        cred = self.get_by_id(user_id, credential_id)
        if cred is None:
            return None
        cred.last_used_at = at or utcnow()
        self.db.flush()
        return cred

    def list_due_for_rotation_reminder(
        self,
        *,
        cutoff: datetime,
        limit: int = 500,
    ) -> list[UserProviderCredential]:
        """Return active credentials whose current rotation cycle started on/before cutoff.

        Excludes credentials already reminded or dismissed during the current rotation cycle.
        """
        cycle_start = func.coalesce(
            UserProviderCredential.last_rotated_at,
            UserProviderCredential.created_at,
        )
        stmt = (
            select(UserProviderCredential)
            .where(
                UserProviderCredential.is_active.is_(True),
                cycle_start <= cutoff,
                or_(
                    UserProviderCredential.last_rotation_reminder_at.is_(None),
                    UserProviderCredential.last_rotation_reminder_at < cycle_start,
                ),
                or_(
                    UserProviderCredential.rotation_reminder_dismissed_at.is_(None),
                    UserProviderCredential.rotation_reminder_dismissed_at < cycle_start,
                ),
            )
            .order_by(cycle_start.asc())
            .limit(max(1, min(limit, 2000)))
        )
        return list(self.db.scalars(stmt).all())


class UserAIConfigRepository(UserScopedRepository[UserAIConfig]):
    model = UserAIConfig

    def get_for_user(self, user_id: UUID) -> UserAIConfig | None:
        stmt = self._base_select(user_id)
        return self.db.scalar(stmt)

    def get_or_create(self, user_id: UUID) -> UserAIConfig:
        existing = self.get_for_user(user_id)
        if existing is not None:
            return existing
        return self.add(UserAIConfig(user_id=user_id, fallback_enabled=True))


class AIUsageLogRepository(UserScopedRepository[AIUsageLog]):
    model = AIUsageLog

    def list_recent(self, user_id: UUID, *, limit: int = 50) -> list[AIUsageLog]:
        safe_limit = max(1, min(limit, 200))
        stmt = (
            self._base_select(user_id)
            .order_by(AIUsageLog.created_at.desc())
            .limit(safe_limit)
        )
        return list(self.db.scalars(stmt).all())

    def summarize_for_user(self, user_id: UUID) -> list[dict[str, object]]:
        stmt = (
            select(
                AIUsageLog.provider,
                AIUsageLog.model,
                func.count(AIUsageLog.id).label("request_count"),
                func.coalesce(func.sum(AIUsageLog.input_tokens), 0).label("input_tokens"),
                func.coalesce(func.sum(AIUsageLog.output_tokens), 0).label("output_tokens"),
                func.sum(
                    case((AIUsageLog.used_fallback.is_(True), 1), else_=0)
                ).label("fallback_count"),
            )
            .where(AIUsageLog.user_id == user_id)
            .group_by(AIUsageLog.provider, AIUsageLog.model)
            .order_by(func.count(AIUsageLog.id).desc())
        )
        rows = self.db.execute(stmt).all()
        return [
            {
                "provider": r.provider,
                "model": r.model,
                "request_count": int(r.request_count or 0),
                "input_tokens": int(r.input_tokens or 0),
                "output_tokens": int(r.output_tokens or 0),
                "fallback_count": int(r.fallback_count or 0),
            }
            for r in rows
        ]


class UserNotificationRepository(UserScopedRepository[UserNotification]):
    """User-scoped repository for persistent in-app notifications."""

    model = UserNotification

    def list_active_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[UserNotification]:
        safe_limit = max(1, min(limit, 200))
        stmt = (
            self._base_select(user_id)
            .where(UserNotification.dismissed_at.is_(None))
            .order_by(UserNotification.created_at.desc())
            .offset(max(0, offset))
            .limit(safe_limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_by_dedupe_key(self, dedupe_key: str) -> UserNotification | None:
        stmt = select(UserNotification).where(UserNotification.dedupe_key == dedupe_key)
        return self.db.scalar(stmt)

    def create_idempotent(
        self,
        *,
        user_id: UUID,
        dedupe_key: str,
        kind: str,
        title: str,
        message: str,
        action_url: str,
        credential_id: UUID | None = None,
        provider: str | None = None,
        created_at: datetime | None = None,
    ) -> tuple[UserNotification, bool]:
        """Insert a notification once per dedupe_key.

        Returns (notification, created). Safe under retries and concurrent workers.
        """
        existing = self.get_by_dedupe_key(dedupe_key)
        if existing is not None:
            return existing, False

        notification = UserNotification(
            user_id=user_id,
            credential_id=credential_id,
            kind=kind,
            provider=provider,
            title=title[:200],
            message=message[:600],
            action_url=action_url[:255],
            dedupe_key=dedupe_key[:160],
            is_read=False,
            created_at=created_at or utcnow(),
        )
        try:
            with self.db.begin_nested():
                self.db.add(notification)
                self.db.flush()
            self.db.refresh(notification)
            return notification, True
        except IntegrityError:
            raced = self.get_by_dedupe_key(dedupe_key)
            if raced is None:
                raise
            return raced, False

    def mark_read(self, user_id: UUID, notification_id: UUID) -> UserNotification | None:
        note = self.get_by_id(user_id, notification_id)
        if note is None:
            return None
        if not note.is_read:
            note.is_read = True
            self.db.flush()
            self.db.refresh(note)
        return note

    def dismiss(
        self,
        user_id: UUID,
        notification_id: UUID,
        *,
        at: datetime | None = None,
    ) -> UserNotification | None:
        note = self.get_by_id(user_id, notification_id)
        if note is None:
            return None
        note.dismissed_at = at or utcnow()
        note.is_read = True
        self.db.flush()
        self.db.refresh(note)
        return note

    def dismiss_for_credential(
        self,
        user_id: UUID,
        credential_id: UUID,
        *,
        kind: str | None = None,
        at: datetime | None = None,
    ) -> int:
        stmt = (
            update(UserNotification)
            .where(
                UserNotification.user_id == user_id,
                UserNotification.credential_id == credential_id,
                UserNotification.dismissed_at.is_(None),
            )
            .values(dismissed_at=at or utcnow(), is_read=True)
        )
        if kind is not None:
            stmt = stmt.where(UserNotification.kind == kind)
        result = self.db.execute(stmt)
        self.db.flush()
        return int(getattr(result, "rowcount", 0) or 0)

    def delete_for_credential(
        self,
        user_id: UUID,
        credential_id: UUID,
        *,
        kind: str | None = None,
    ) -> int:
        stmt = delete(UserNotification).where(
            UserNotification.user_id == user_id,
            UserNotification.credential_id == credential_id,
        )
        if kind is not None:
            stmt = stmt.where(UserNotification.kind == kind)
        result = self.db.execute(stmt)
        self.db.flush()
        return int(getattr(result, "rowcount", 0) or 0)
