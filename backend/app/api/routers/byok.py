"""Authenticated BYOK credential, AI provider config, and usage routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.auth import User
from app.models.byok import UserProviderCredential
from app.models.enums import CredentialType
from app.providers.registry import list_provider_specs
from app.schemas.byok import (
    BYOKSetupStatusRead,
    CredentialRead,
    CredentialTestResponse,
    CredentialUpdateRequest,
    CredentialUpsertRequest,
    ModelInfoRead,
    ProviderCatalogItem,
    UsageLogRead,
    UsageResponse,
    UsageSummaryItem,
    UserAIConfigRead,
    UserAIConfigUpdateRequest,
    UserNotificationRead,
)
from app.schemas.common import MessageResponse
from app.services.byok.rotation import compute_rotation_status
from app.services.byok.service import BYOKService

router = APIRouter(prefix="/byok", tags=["byok"])


def _serialize_credential(
    cred: UserProviderCredential,
    settings: Settings,
) -> CredentialRead:
    age_days, rotation_due, next_rotation_due_at = compute_rotation_status(
        cred, reminder_days=settings.byok_rotation_reminder_days
    )
    return CredentialRead(
        id=cred.id,
        provider=cred.provider,
        credential_type=cred.credential_type,
        display_label=cred.display_label,
        key_hint=cred.key_hint,
        base_url_host=cred.base_url_host,
        is_active=cred.is_active,
        validation_status=cred.validation_status,
        last_validated_at=cred.last_validated_at,
        last_validation_error=cred.last_validation_error,
        last_used_at=cred.last_used_at,
        last_rotated_at=cred.last_rotated_at,
        last_rotation_reminder_at=cred.last_rotation_reminder_at,
        rotation_reminder_dismissed_at=cred.rotation_reminder_dismissed_at,
        age_days=age_days,
        rotation_due=rotation_due,
        next_rotation_due_at=next_rotation_due_at,
        created_at=cred.created_at,
        updated_at=cred.updated_at,
    )


def _serialize_config(service: BYOKService, user_id: UUID) -> UserAIConfigRead:
    cfg = service.get_ai_config(user_id)
    primary_slug: str | None = None
    backup_slug: str | None = None
    if cfg.primary_provider_id is not None:
        p = service.creds.get_by_id(user_id, cfg.primary_provider_id)
        primary_slug = p.provider if p is not None else None
    if cfg.backup_provider_id is not None:
        b = service.creds.get_by_id(user_id, cfg.backup_provider_id)
        backup_slug = b.provider if b is not None else None
    return UserAIConfigRead(
        primary_provider_id=cfg.primary_provider_id,
        backup_provider_id=cfg.backup_provider_id,
        primary_provider=primary_slug,
        backup_provider=backup_slug,
        primary_model=cfg.primary_model,
        backup_model=cfg.backup_model,
        fallback_enabled=cfg.fallback_enabled,
    )


@router.get("/providers", response_model=list[ProviderCatalogItem])
def get_provider_catalog(
    credential_type: CredentialType | None = Query(default=None),
    _user: User = Depends(get_current_user),
) -> list[ProviderCatalogItem]:
    """Return the supported BYOK provider catalog with recommended defaults."""
    specs = list_provider_specs(credential_type)
    return [
        ProviderCatalogItem(
            slug=s.slug,
            display_name=s.display_name,
            credential_type=s.credential_type,
            description=s.description,
            default_base_url=s.default_base_url,
            requires_base_url=s.requires_base_url,
            supports_base_url_override=s.supports_base_url_override,
            supports_model_discovery=s.supports_model_discovery,
            supports_video_analysis=s.supports_video_analysis,
            supports_structured_output=s.supports_structured_output,
            recommended_role=s.recommended_role,
            suggested_models=list(s.suggested_models),
            docs_url=s.docs_url,
            key_placeholder=s.key_placeholder,
        )
        for s in specs
    ]


@router.get("/status", response_model=BYOKSetupStatusRead)
def get_byok_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BYOKSetupStatusRead:
    """Return BYOK onboarding completion status without exposing any secret material."""
    status = BYOKService(db, settings=settings).get_setup_status(user.id)
    return BYOKSetupStatusRead(
        setup_complete=status.setup_complete,
        encryption_configured=status.encryption_configured,
        platform_api_keys_enabled=status.platform_api_keys_enabled,
        youtube_configured=status.youtube_configured,
        youtube_validated=status.youtube_validated,
        youtube_status=status.youtube_status,
        primary_configured=status.primary_configured,
        primary_validated=status.primary_validated,
        primary_provider=status.primary_provider,
        primary_model=status.primary_model,
        backup_configured=status.backup_configured,
        backup_validated=status.backup_validated,
        backup_provider=status.backup_provider,
        backup_model=status.backup_model,
        fallback_enabled=status.fallback_enabled,
        missing_steps=status.missing_steps,
    )


@router.get("/credentials", response_model=list[CredentialRead])
def list_credentials(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[CredentialRead]:
    """List the caller's connected BYOK credentials (masked hints only)."""
    rows = BYOKService(db, settings=settings).list_credentials(user.id)
    return [_serialize_credential(r, settings) for r in rows]


@router.post("/credentials", response_model=CredentialRead, status_code=201)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def upsert_credential(
    request: Request,
    response: Response,
    payload: CredentialUpsertRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CredentialRead:
    """Add or replace an encrypted API credential for the authenticated user."""
    service = BYOKService(db, settings=settings)
    row = service.upsert_credential(
        user.id,
        provider=payload.provider,
        credential_type=payload.credential_type,
        api_key=payload.api_key,
        base_url=payload.base_url,
        display_label=payload.display_label,
        is_active=payload.is_active,
    )
    db.commit()
    return _serialize_credential(row, settings)


@router.patch("/credentials/{credential_id}", response_model=CredentialRead)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def update_credential(
    request: Request,
    response: Response,
    credential_id: UUID,
    payload: CredentialUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CredentialRead:
    """Update an existing user-owned credential (re-encrypts on key or base URL change)."""
    service = BYOKService(db, settings=settings)
    row = service.update_credential(
        user.id,
        credential_id,
        api_key=payload.api_key,
        base_url=payload.base_url,
        display_label=payload.display_label,
        is_active=payload.is_active,
    )
    db.commit()
    return _serialize_credential(row, settings)


@router.post("/credentials/{credential_id}/mark-rotated", response_model=CredentialRead)
def mark_credential_rotated(
    credential_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CredentialRead:
    """Reset the rotation timestamp and clear active reminders for a user-owned credential."""
    row = BYOKService(db, settings=settings).mark_credential_rotated(user.id, credential_id)
    db.commit()
    return _serialize_credential(row, settings)


@router.post("/credentials/{credential_id}/dismiss-reminder", response_model=CredentialRead)
def dismiss_rotation_reminder(
    credential_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CredentialRead:
    """Dismiss the current rotation reminder for a user-owned credential."""
    row = BYOKService(db, settings=settings).dismiss_rotation_reminder(user.id, credential_id)
    db.commit()
    return _serialize_credential(row, settings)


@router.delete("/credentials/{credential_id}", response_model=MessageResponse)
def delete_credential(
    credential_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Delete a user-owned credential and clear any primary/backup references to it."""
    BYOKService(db, settings=settings).delete_credential(user.id, credential_id)
    db.commit()
    return MessageResponse(message="Credential deleted.")


@router.post("/credentials/{credential_id}/test", response_model=CredentialTestResponse)
@limiter.limit(lambda: get_settings().rate_limit_ai)
async def test_credential(
    request: Request,
    response: Response,
    credential_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CredentialTestResponse:
    """Validate a stored credential against its upstream provider API."""
    service = BYOKService(db, settings=settings)
    cred, result = await service.validate_credential(user.id, credential_id)
    db.commit()
    return CredentialTestResponse(
        credential=_serialize_credential(cred, settings),
        ok=result.ok,
        status=result.status,
        message=result.message,
        error_code=result.error_code,
        available_models=[
            ModelInfoRead(
                id=m.id,
                display_name=m.display_name,
                context_window=m.context_window,
                supports_structured_output=m.supports_structured_output,
                supports_video_url=m.supports_video_url,
            )
            for m in result.available_models
        ],
    )


@router.get("/credentials/{credential_id}/models", response_model=list[ModelInfoRead])
@limiter.limit(lambda: get_settings().rate_limit_ai)
async def list_credential_models(
    request: Request,
    response: Response,
    credential_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ModelInfoRead]:
    """Dynamically list supported models for a user-owned LLM credential."""
    models = await BYOKService(db, settings=settings).list_models_for_credential(
        user.id, credential_id
    )
    return [
        ModelInfoRead(
            id=m.id,
            display_name=m.display_name,
            context_window=m.context_window,
            supports_structured_output=m.supports_structured_output,
            supports_video_url=m.supports_video_url,
        )
        for m in models
    ]


@router.get("/config", response_model=UserAIConfigRead)
def get_ai_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserAIConfigRead:
    """Get the caller's primary/backup LLM selection and fallback preference."""
    service = BYOKService(db, settings=settings)
    data = _serialize_config(service, user.id)
    db.commit()
    return data


@router.patch("/config", response_model=UserAIConfigRead)
def update_ai_config(
    payload: UserAIConfigUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserAIConfigRead:
    """Update the caller's primary/backup providers, model IDs, and fallback setting."""
    service = BYOKService(db, settings=settings)
    service.update_ai_config(
        user.id,
        primary_provider_id=payload.primary_provider_id,
        backup_provider_id=payload.backup_provider_id,
        primary_model=payload.primary_model,
        backup_model=payload.backup_model,
        fallback_enabled=payload.fallback_enabled,
        fields_set=set(payload.model_fields_set),
    )
    db.commit()
    return _serialize_config(service, user.id)


@router.get("/notifications", response_model=list[UserNotificationRead])
def list_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[UserNotificationRead]:
    """Return active (undismissed) BYOK notifications for the authenticated user."""
    rows = BYOKService(db, settings=settings).list_notifications(user.id, limit=limit)
    return [UserNotificationRead.model_validate(row) for row in rows]


@router.post("/notifications/{notification_id}/dismiss", response_model=UserNotificationRead)
def dismiss_notification(
    notification_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserNotificationRead:
    """Dismiss a user-owned BYOK notification."""
    row = BYOKService(db, settings=settings).dismiss_notification(user.id, notification_id)
    db.commit()
    return UserNotificationRead.model_validate(row)


@router.get("/usage", response_model=UsageResponse)
def get_usage(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UsageResponse:
    """Return aggregated per-provider usage summary and recent logs for the caller."""
    service = BYOKService(db, settings=settings)
    summary_rows = service.usage.summarize_for_user(user.id)
    recent_rows = service.usage.list_recent(user.id, limit=limit)
    return UsageResponse(
        summary=[
            UsageSummaryItem(
                provider=str(r["provider"]),
                model=str(r["model"]),
                request_count=int(str(r["request_count"])),
                input_tokens=int(str(r["input_tokens"])),
                output_tokens=int(str(r["output_tokens"])),
                fallback_count=int(str(r["fallback_count"])),
            )
            for r in summary_rows
        ],
        recent=[UsageLogRead.model_validate(row) for row in recent_rows],
    )
