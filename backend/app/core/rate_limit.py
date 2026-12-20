"""Rate limiting configuration using slowapi."""

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import get_settings


def _rate_limit_key(request: Request) -> str:
    """Use authenticated user id when available, otherwise client IP."""
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return f"user:{user_id}"
    return get_remote_address(request)


def create_limiter() -> Limiter:
    """Create a slowapi Limiter configured from application settings."""
    settings = get_settings()
    storage_uri = settings.redis_url if settings.is_production else "memory://"
    return Limiter(
        key_func=_rate_limit_key,
        default_limits=[settings.rate_limit_default],
        storage_uri=storage_uri,
        headers_enabled=True,
    )


limiter = create_limiter()
