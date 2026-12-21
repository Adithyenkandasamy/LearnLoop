"""Rate limiting configuration using slowapi."""

import logging
from urllib.parse import urlparse

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _rate_limit_key(request: Request) -> str:
    """Use authenticated user id when available, otherwise client IP."""
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return f"user:{user_id}"
    return get_remote_address(request)


def resolve_rate_limit_storage_uri(environment: str, redis_url: str) -> str:
    """Use Redis in production only when a non-localhost REDIS_URL is configured."""
    if environment != "production":
        return "memory://"
    cleaned = (redis_url or "").strip()
    if not cleaned:
        logger.warning("REDIS_URL not configured in production; using in-memory rate limiting.")
        return "memory://"
    host = (urlparse(cleaned).hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1", ""):
        logger.warning(
            "REDIS_URL points to local host (%s) in production; "
            "falling back to in-memory rate limiting so serverless requests do not fail.",
            host or "empty",
        )
        return "memory://"
    return cleaned


def create_limiter() -> Limiter:
    """Create a slowapi Limiter configured from application settings."""
    settings = get_settings()
    storage_uri = resolve_rate_limit_storage_uri(settings.environment, settings.redis_url)
    return Limiter(
        key_func=_rate_limit_key,
        default_limits=[settings.rate_limit_default],
        storage_uri=storage_uri,
        headers_enabled=True,
    )


limiter = create_limiter()
