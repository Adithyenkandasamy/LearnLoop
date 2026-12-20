"""Security helpers: Argon2 password hashing, JWT access tokens, refresh & CSRF tokens."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings, get_settings
from app.core.errors import AuthenticationError

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Check whether a stored Argon2 hash should be upgraded."""
    return _password_hasher.check_needs_rehash(password_hash)


def hash_token(raw_token: str) -> str:
    """Hash an opaque refresh or password-reset token with SHA-256."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_token_hash(raw_token: str, token_hash: str) -> bool:
    """Constant-time verification of an opaque token against its SHA-256 hash."""
    return hmac.compare_digest(hash_token(raw_token), token_hash)


def generate_opaque_token(nbytes: int = 32) -> tuple[str, str]:
    """Generate a URL-safe opaque token and its SHA-256 hash."""
    raw = secrets.token_urlsafe(nbytes)
    return raw, hash_token(raw)


def generate_refresh_token() -> tuple[str, str]:
    """Generate a rotating refresh token (raw, sha256_hash)."""
    return generate_opaque_token(48)


def generate_password_reset_token() -> tuple[str, str]:
    """Generate a single-use password reset token (raw, sha256_hash)."""
    return generate_opaque_token(32)


def generate_csrf_token() -> str:
    """Generate a double-submit CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(cookie_token: str | None, header_token: str | None) -> bool:
    """Constant-time comparison for double-submit CSRF cookie and header."""
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token, header_token)


def create_access_token(
    user_id: UUID | str,
    *,
    settings: Settings | None = None,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, datetime]:
    """Create a signed JWT access token and return (token, expires_at_utc)."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=cfg.access_token_expire_minutes))

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(12),
    }
    if extra_claims:
        payload.update(extra_claims)

    token = jwt.encode(payload, cfg.jwt_secret, algorithm=cfg.jwt_algorithm)
    return token, expire


def decode_access_token(
    token: str,
    *,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    cfg = settings or get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            cfg.jwt_secret,
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "exp", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Access token has expired", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid access token", code="invalid_token") from exc

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type", code="invalid_token_type")

    return payload
