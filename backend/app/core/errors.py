"""Structured domain and HTTP-mappable error hierarchy."""

from typing import Any


class AppError(Exception):
    """Base structured error with machine-readable code and HTTP status."""

    status_code: int = 500
    default_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Serialize error into a consistent JSON response payload."""
        payload: dict[str, Any] = {
            "error": {
                "code": self.code,
                "message": self.message,
            }
        }
        if self.details:
            payload["error"]["details"] = self.details
        return payload


class AuthenticationError(AppError):
    status_code = 401
    default_code = "authentication_failed"


class AuthorizationError(AppError):
    status_code = 403
    default_code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    default_code = "not_found"


class ConflictError(AppError):
    status_code = 409
    default_code = "conflict"


class ValidationError(AppError):
    status_code = 422
    default_code = "validation_error"


class RateLimitError(AppError):
    status_code = 429
    default_code = "rate_limited"


class ExternalServiceError(AppError):
    status_code = 502
    default_code = "external_service_error"


class ServiceDisabledError(AppError):
    status_code = 503
    default_code = "service_disabled"
