"""Shared FastAPI dependencies: DB session, JWT auth, CSRF, cookies, timezone."""

from __future__ import annotations

from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import AuthenticationError, AuthorizationError, ValidationError
from app.core.security import decode_access_token, verify_csrf_token
from app.models.auth import User
from app.repositories.auth import UserRepository

_bearer_scheme = HTTPBearer(auto_error=False)


def validate_iana_timezone(tz_name: str) -> str:
    """Validate that a timezone string is a valid IANA timezone name."""
    cleaned = tz_name.strip()
    try:
        ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError(
            f"Invalid IANA timezone: {tz_name!r}",
            code="invalid_timezone",
        ) from exc
    return cleaned


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Authenticate the caller via Bearer JWT access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication required", code="missing_token")

    payload = decode_access_token(credentials.credentials, settings=settings)
    raw_sub = payload.get("sub")
    try:
        user_id = UUID(str(raw_sub))
    except (ValueError, TypeError) as exc:
        raise AuthenticationError("Invalid token subject", code="invalid_token") from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or inactive", code="inactive_user")

    request.state.user_id = str(user.id)
    return user


def require_csrf(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Validate double-submit CSRF cookie and header for cookie-authenticated endpoints."""
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)
    if not verify_csrf_token(cookie_token, header_token):
        raise AuthorizationError("Invalid or missing CSRF token", code="csrf_invalid")


def set_auth_cookies(
    response: Response,
    *,
    refresh_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Attach rotating httpOnly refresh cookie and JS-readable CSRF cookie."""
    max_age = settings.refresh_token_expire_days * 24 * 60 * 60
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )


def clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    """Clear refresh and CSRF cookies with matching attributes on logout or account deletion."""
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
