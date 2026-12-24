"""Idempotent API key rotation reminder calculation and periodic scheduling."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.core.errors import ValidationError
from app.models.byok import UserProviderCredential
from app.providers.registry import get_provider_spec
from app.repositories.byok import ProviderCredentialRepository, UserNotificationRepository

logger = logging.getLogger(__name__)

ROTATION_REMINDER_KIND = "api_key_rotation_reminder"
ROTATION_ACTION_URL = "/settings/api-providers"
DEFAULT_ROTATION_REMINDER_DAYS = 90


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize a datetime (possibly naive from SQLite) to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_rotation_status(
    cred: UserProviderCredential,
    *,
    now: datetime | None = None,
    reminder_days: int = DEFAULT_ROTATION_REMINDER_DAYS,
) -> tuple[int, bool, datetime]:
    """Compute (age_days, rotation_due, next_rotation_due_at) for a credential."""
    effective_days = max(1, reminder_days)
    current_time = _ensure_utc(now or datetime.now(UTC))
    cycle_start = _ensure_utc(cred.last_rotated_at or cred.created_at)
    age_days = max(0, (current_time - cycle_start).days)
    next_rotation_due_at = cycle_start + timedelta(days=effective_days)
    dismissed_at = (
        _ensure_utc(cred.rotation_reminder_dismissed_at)
        if cred.rotation_reminder_dismissed_at is not None
        else None
    )
    dismissed_this_cycle = dismissed_at is not None and dismissed_at >= cycle_start
    rotation_due = cred.is_active and age_days >= effective_days and not dismissed_this_cycle
    return age_days, rotation_due, next_rotation_due_at


def build_rotation_dedupe_key(
    credential_id: UUID,
    cycle_start: datetime,
    reminder_days: int,
) -> str:
    """Build deterministic idempotency key for a credential's rotation reminder cycle."""
    cycle_date_iso = _ensure_utc(cycle_start).date().isoformat()
    return f"rotation:{credential_id}:{cycle_date_iso}:{max(1, reminder_days)}"


def build_rotation_message(provider_display_name: str, age_days: int) -> str:
    """Build user-facing 90-day rotation reminder copy (contains zero secret material)."""
    return (
        f"Security reminder: Your {provider_display_name} API key was connected {age_days} "
        "days ago. We recommend rotating it to maintain account security. "
        "Visit API Provider Settings to update your key."
    )


def _provider_display_name(provider_slug: str) -> str:
    try:
        return get_provider_spec(provider_slug).display_name
    except ValidationError:
        return provider_slug.replace("_", " ").title()


def process_due_rotation_reminders(
    session_factory: sessionmaker[Session] | None = None,
    *,
    now: datetime | None = None,
    reminder_days: int | None = None,
    limit: int = 500,
) -> int:
    """Create idempotent in-app notifications for active credentials due for rotation.

    Never deletes credentials, never decrypts secrets, and never logs API keys.
    Returns the number of newly created reminder notifications.
    """
    settings = get_settings()
    effective_days = max(
        1,
        reminder_days if reminder_days is not None else settings.byok_rotation_reminder_days,
    )
    current_time = _ensure_utc(now or datetime.now(UTC))
    cutoff = current_time - timedelta(days=effective_days)
    factory = session_factory or get_sessionmaker()

    created_count = 0
    with factory() as db:
        cred_repo = ProviderCredentialRepository(db)
        notif_repo = UserNotificationRepository(db)
        due_creds = cred_repo.list_due_for_rotation_reminder(cutoff=cutoff, limit=limit)

        for cred in due_creds:
            cycle_start = _ensure_utc(cred.last_rotated_at or cred.created_at)
            age_days = max(0, (current_time - cycle_start).days)
            if age_days < effective_days:
                continue
            if (
                cred.last_rotation_reminder_at is not None
                and _ensure_utc(cred.last_rotation_reminder_at) >= cycle_start
            ):
                continue
            if (
                cred.rotation_reminder_dismissed_at is not None
                and _ensure_utc(cred.rotation_reminder_dismissed_at) >= cycle_start
            ):
                continue

            display_name = _provider_display_name(cred.provider)
            dedupe_key = build_rotation_dedupe_key(cred.id, cycle_start, effective_days)
            title = f"Rotate your {display_name} API key"
            message = build_rotation_message(display_name, age_days)

            _, created = notif_repo.create_idempotent(
                user_id=cred.user_id,
                dedupe_key=dedupe_key,
                kind=ROTATION_REMINDER_KIND,
                title=title,
                message=message,
                action_url=ROTATION_ACTION_URL,
                credential_id=cred.id,
                provider=cred.provider,
                created_at=current_time,
            )
            cred.last_rotation_reminder_at = current_time
            if created:
                created_count += 1

        db.commit()

    if created_count > 0:
        logger.info("Created %d API key rotation reminder notification(s).", created_count)
    return created_count
