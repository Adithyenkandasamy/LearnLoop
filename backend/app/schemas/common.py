"""Shared Pydantic v2 schema bases and pagination/error envelopes."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    """Base schema configured for ORM attribute loading."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class IdentifiedSchema(BaseSchema):
    id: UUID


class TimestampedSchema(IdentifiedSchema):
    created_at: datetime
    updated_at: datetime


class PaginatedResponse[T](BaseSchema):
    items: list[T]
    total: int
    limit: int
    offset: int


class MessageResponse(BaseSchema):
    message: str


class ErrorDetail(BaseSchema):
    code: str
    message: str
    details: dict[str, object] | None = None


class ErrorResponse(BaseSchema):
    error: ErrorDetail
