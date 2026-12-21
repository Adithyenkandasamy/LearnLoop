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
    """Report which integrations are configured without ever leaking secret values."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    gemini_ok = bool(settings.gemini_api_key and settings.gemini_api_key.strip())
    anthropic_ok = bool(settings.anthropic_api_key and settings.anthropic_api_key.strip())
    llm_ok = gemini_ok if settings.llm_provider == "gemini" else anthropic_ok
    return {
        "app_name": settings.app_name,
        "environment": settings.environment,
        "database": "connected" if db_ok else "unavailable",
        "database_dialect": "sqlite" if settings.is_sqlite else "postgresql",
        "integrations": {
            "llm_provider": settings.llm_provider,
            "llm_configured": llm_ok,
            "gemini_configured": gemini_ok,
            "gemini_model": settings.gemini_model,
            "anthropic_configured": anthropic_ok,
            "anthropic_model": settings.anthropic_model,
            "youtube_configured": bool(
                settings.youtube_api_key and settings.youtube_api_key.strip()
            ),
            "unofficial_transcripts_enabled": settings.enable_unofficial_transcripts,
        },
        "rate_limit_backend": (
            "redis"
            if resolve_rate_limit_storage_uri(settings.environment, settings.redis_url)
            != "memory://"
            else "memory"
        ),
    }
