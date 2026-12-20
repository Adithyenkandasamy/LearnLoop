"""Authentication routes: signup, login, refresh rotation, logout, password reset."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_auth_cookies,
    require_csrf,
    set_auth_cookies,
    validate_iana_timezone,
)
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.errors import AuthenticationError, ConflictError, ValidationError
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    generate_password_reset_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    needs_password_rehash,
    verify_password,
)
from app.models.auth import PasswordResetToken, RefreshToken, User, UserPreferences
from app.models.progress import Streak
from app.repositories.auth import (
    PasswordResetTokenRepository,
    RefreshTokenRepository,
    UserPreferencesRepository,
    UserRepository,
)
from app.repositories.progress import StreakRepository
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    UserPreferencesRead,
    UserRead,
)
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_session_tokens(
    db: Session,
    response: Response,
    request: Request,
    user: User,
    settings: Settings,
    *,
    family_id: object | None = None,
) -> tuple[str, datetime, RefreshToken]:
    access_token, expires_at = create_access_token(user.id, settings=settings)
    raw_refresh, refresh_hash = generate_refresh_token()
    csrf_token = generate_csrf_token()
    fam = family_id if family_id is not None else uuid4()
    refresh_row = RefreshTokenRepository(db).add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            family_id=fam,
            user_agent=(request.headers.get("user-agent") or "")[:512] or None,
            ip_address=request.client.host if request.client else None,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    set_auth_cookies(
        response,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
        settings=settings,
    )
    return access_token, expires_at, refresh_row


def _serialize_user(user: User, prefs: UserPreferences | None) -> UserRead:
    return UserRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
        preferences=UserPreferencesRead.model_validate(prefs) if prefs else None,
    )


@router.post("/signup", response_model=AuthTokenResponse, status_code=201)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def signup(
    request: Request,
    response: Response,
    payload: SignupRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    tz = validate_iana_timezone(payload.timezone)
    normalized_email = payload.email.strip().lower()
    user_repo = UserRepository(db)
    if user_repo.exists_by_email(normalized_email):
        raise ConflictError("An account with this email already exists", code="email_exists")

    user = user_repo.add(
        User(
            email=normalized_email,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name.strip(),
            last_login_at=datetime.now(UTC),
        )
    )
    prefs = UserPreferencesRepository(db).add(UserPreferences(user_id=user.id, timezone=tz))
    StreakRepository(db).add(Streak(user_id=user.id))
    access_token, expires_at, _ = _issue_session_tokens(db, response, request, user, settings)
    db.commit()
    return AuthTokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        user=_serialize_user(user, prefs),
    )


@router.post("/login", response_model=AuthTokenResponse)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    user_repo = UserRepository(db)
    user = user_repo.get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise AuthenticationError("Account is disabled", code="inactive_user")

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.last_login_at = datetime.now(UTC)
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    access_token, expires_at, _ = _issue_session_tokens(db, response, request, user, settings)
    db.commit()
    return AuthTokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        user=_serialize_user(user, prefs),
    )


def _clear_cookies_error_response(
    exc: AuthenticationError, settings: Settings
) -> JSONResponse:
    """Return an error JSONResponse with cleared auth cookies (not lost to exception handlers)."""
    err_resp = JSONResponse(status_code=exc.status_code, content=exc.to_dict())
    clear_auth_cookies(err_resp, settings=settings)
    return err_resp


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    dependencies=[Depends(require_csrf)],
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse | JSONResponse:
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if not raw_refresh:
        return _clear_cookies_error_response(
            AuthenticationError("Missing refresh token cookie", code="missing_refresh_token"),
            settings,
        )

    rt_repo = RefreshTokenRepository(db)
    token_row = rt_repo.get_by_hash(hash_token(raw_refresh))
    if token_row is None:
        return _clear_cookies_error_response(
            AuthenticationError("Invalid refresh token", code="invalid_refresh_token"),
            settings,
        )

    now = datetime.now(UTC)
    expires_at = token_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    # Reuse detection: revoked token presented again -> revoke entire family.
    if token_row.revoked_at is not None:
        rt_repo.revoke_family(token_row.user_id, token_row.family_id)
        db.commit()
        return _clear_cookies_error_response(
            AuthenticationError("Refresh token has been revoked", code="refresh_token_reused"),
            settings,
        )

    if expires_at <= now:
        token_row.revoked_at = now
        db.commit()
        return _clear_cookies_error_response(
            AuthenticationError("Refresh token expired", code="refresh_token_expired"),
            settings,
        )

    user = UserRepository(db).get_by_id(token_row.user_id)
    if user is None or not user.is_active:
        return _clear_cookies_error_response(
            AuthenticationError("User not found or inactive", code="inactive_user"),
            settings,
        )

    token_row.revoked_at = now
    access_token, access_exp, new_row = _issue_session_tokens(
        db,
        response,
        request,
        user,
        settings,
        family_id=token_row.family_id,
    )
    token_row.replaced_by_id = new_row.id
    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    db.commit()
    return AuthTokenResponse(
        access_token=access_token,
        expires_at=access_exp,
        user=_serialize_user(user, prefs),
    )


@router.post("/logout", response_model=MessageResponse, dependencies=[Depends(require_csrf)])
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if raw_refresh:
        rt_repo = RefreshTokenRepository(db)
        token_row = rt_repo.get_by_hash(hash_token(raw_refresh))
        if token_row is not None and token_row.revoked_at is None:
            rt_repo.revoke_family(token_row.user_id, token_row.family_id)
            db.commit()
    clear_auth_cookies(response, settings=settings)
    return MessageResponse(message="Logged out successfully.")


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def forgot_password(
    request: Request,
    response: Response,
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    user = UserRepository(db).get_by_email(payload.email)
    if user is not None and user.is_active:
        _, token_hash = generate_password_reset_token()
        PasswordResetTokenRepository(db).add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=datetime.now(UTC)
                + timedelta(minutes=settings.password_reset_expire_minutes),
            )
        )
        db.commit()
    # Always return generic message to avoid account enumeration.
    return MessageResponse(
        message="If an account matches that email, a password reset link has been queued."
    )


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def reset_password(
    request: Request,
    response: Response,
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    reset_repo = PasswordResetTokenRepository(db)
    token_row = reset_repo.get_by_hash(hash_token(payload.token))
    now = datetime.now(UTC)
    if token_row is None or token_row.used_at is not None:
        raise ValidationError("Invalid or already used reset token", code="invalid_reset_token")
    expires_at = token_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise ValidationError("Reset token has expired", code="reset_token_expired")

    user = UserRepository(db).get_by_id(token_row.user_id)
    if user is None:
        raise ValidationError("Invalid reset token", code="invalid_reset_token")

    user.password_hash = hash_password(payload.new_password)
    token_row.used_at = now
    RefreshTokenRepository(db).revoke_all_for_user(user.id)
    db.commit()
    return MessageResponse(message="Password has been reset. Please log in again.")
