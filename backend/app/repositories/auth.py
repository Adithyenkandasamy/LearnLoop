"""Repositories for users, preferences, refresh tokens, and reset tokens."""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from sqlalchemy import CursorResult, select, update

from app.models.auth import PasswordResetToken, RefreshToken, User, UserPreferences
from app.repositories.base import BaseRepository, UserScopedRepository


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_id(self, user_id: UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return self.db.scalar(select(User).where(User.email == normalized))

    def exists_by_email(self, email: str) -> bool:
        return self.get_by_email(email) is not None


class UserPreferencesRepository(UserScopedRepository[UserPreferences]):
    model = UserPreferences

    def get_for_user(self, user_id: UUID) -> UserPreferences | None:
        return self.db.scalar(self._base_select(user_id))

    def get_or_create(self, user_id: UUID, *, timezone: str = "UTC") -> UserPreferences:
        prefs = self.get_for_user(user_id)
        if prefs is not None:
            return prefs
        return self.add(UserPreferences(user_id=user_id, timezone=timezone))


class RefreshTokenRepository(UserScopedRepository[RefreshToken]):
    model = RefreshToken

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        return self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))

    def revoke_family(self, user_id: UUID, family_id: UUID) -> int:
        now = datetime.now(UTC)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        result = cast(CursorResult[tuple[()]], self.db.execute(stmt))
        self.db.flush()
        return int(result.rowcount or 0)

    def revoke_all_for_user(self, user_id: UUID) -> int:
        now = datetime.now(UTC)
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        result = cast(CursorResult[tuple[()]], self.db.execute(stmt))
        self.db.flush()
        return int(result.rowcount or 0)


class PasswordResetTokenRepository(UserScopedRepository[PasswordResetToken]):
    model = PasswordResetToken

    def get_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        return self.db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )

    def mark_used(self, user_id: UUID, token_id: UUID) -> PasswordResetToken | None:
        token = self.get_by_id(user_id, token_id)
        if token is None:
            return None
        token.used_at = datetime.now(UTC)
        return self.save(token)
