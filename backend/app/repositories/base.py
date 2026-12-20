"""Base repository classes enforcing strict per-user data isolation."""

from collections.abc import Sequence
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.db import Base
from app.core.errors import NotFoundError


class HasUserId(Protocol):
    id: Any
    user_id: Any


class BaseRepository[ModelT: Base]:
    """Minimal generic SQLAlchemy 2.0 repository."""

    model: type[ModelT]

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, instance: ModelT) -> ModelT:
        self.db.add(instance)
        self.db.flush()
        self.db.refresh(instance)
        return instance

    def add_all(self, instances: Sequence[ModelT]) -> list[ModelT]:
        self.db.add_all(instances)
        self.db.flush()
        return list(instances)

    def delete(self, instance: ModelT) -> None:
        self.db.delete(instance)
        self.db.flush()

    def save(self, instance: ModelT) -> ModelT:
        self.db.flush()
        self.db.refresh(instance)
        return instance


class UserScopedRepository[UserModelT: Base](BaseRepository[UserModelT]):
    """Repository requiring user_id on every read/update/delete query."""

    def _base_select(self, user_id: UUID) -> Select[UserModelT]:
        model_any: Any = self.model
        return select(self.model).where(model_any.user_id == user_id)

    def get_by_id(self, user_id: UUID, record_id: UUID) -> UserModelT | None:
        model_any: Any = self.model
        stmt = self._base_select(user_id).where(model_any.id == record_id)
        return self.db.scalar(stmt)

    def get_or_raise(self, user_id: UUID, record_id: UUID) -> UserModelT:
        record = self.get_by_id(user_id, record_id)
        if record is None:
            raise NotFoundError(
                f"{self.model.__name__} not found",
                code=f"{self.model.__tablename__}_not_found",
            )
        return record

    def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[UserModelT]:
        stmt = self._base_select(user_id).limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    def count_for_user(self, user_id: UUID) -> int:
        model_any: Any = self.model
        stmt = select(func.count()).select_from(self.model).where(model_any.user_id == user_id)
        return int(self.db.scalar(stmt) or 0)

    def delete_by_id(self, user_id: UUID, record_id: UUID) -> bool:
        record = self.get_by_id(user_id, record_id)
        if record is None:
            return False
        self.db.delete(record)
        self.db.flush()
        return True
