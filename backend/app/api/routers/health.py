"""Health check and non-secret integration configuration endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.rate_limit import resolve_rate_limit_storage_uri

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, object]:
    """Liveness and database connectivity check."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
    }


@router.get("/health/config")
def health_config(
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Report non-secret integration config in dev/test; minimize metadata in prod/staging."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    if settings.is_restricted_env:
        return {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
        }
    platform_enabled = settings.platform_api_keys_enabled
    gemini_ok = platform_enabled and bool(
        settings.gemini_api_key and settings.gemini_api_key.strip()
    )
    anthropic_ok = platform_enabled and bool(
        settings.anthropic_api_key and settings.anthropic_api_key.strip()
    )
    youtube_ok = platform_enabled and bool(
        settings.youtube_api_key and settings.youtube_api_key.strip()
    )
    llm_ok = gemini_ok if settings.llm_provider == "gemini" else anthropic_ok
    return {
        "app_name": settings.app_name,
        "environment": settings.environment,
        "database": "connected" if db_ok else "unavailable",
        "database_dialect": "sqlite" if settings.is_sqlite else "postgresql",
        "byok_only": True,
        "platform_api_keys_enabled": platform_enabled,
        "encryption_configured": bool(
            settings.byok_encryption_key and settings.byok_encryption_key.strip()
        ),
        "integrations": {
            "llm_provider": settings.llm_provider,
            "llm_configured": llm_ok,
            "gemini_configured": gemini_ok,
            "gemini_model": settings.gemini_model,
            "anthropic_configured": anthropic_ok,
            "anthropic_model": settings.anthropic_model,
            "youtube_configured": youtube_ok,
            "unofficial_transcripts_enabled": settings.enable_unofficial_transcripts,
            "byok_only": True,
            "platform_api_keys_enabled": platform_enabled,
        },
        "rate_limit_backend": (
            "redis"
            if resolve_rate_limit_storage_uri(settings.environment, settings.redis_url)
            != "memory://"
            else "memory"
        ),
    }
