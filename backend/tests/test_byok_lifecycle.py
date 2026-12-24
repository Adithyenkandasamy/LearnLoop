"""Comprehensive lifecycle, startup validation, rotation reminder, and security tests for BYOK."""

from __future__ import annotations

import logging
import threading
from collections.abc import AsyncIterator, Generator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TypeVar
from unittest.mock import patch
from uuid import UUID, uuid4

import app.models  # noqa: F401
import httpx
import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings, get_settings
from app.core.crypto import (
    EncryptionError,
    build_aad,
    decrypt_secret,
    encrypt_secret,
    generate_encryption_key,
    validate_master_key_on_startup,
)
from app.core.db import Base, create_db_engine, get_db, get_sessionmaker
from app.core.errors import ServiceDisabledError
from app.core.rate_limit import limiter
from app.main import create_app
from app.models.auth import User
from app.models.byok import AIUsageLog, UserNotification, UserProviderCredential
from app.models.course import Course, CourseVideo, Transcript, Video
from app.models.enums import (
    CourseSourceType,
    CourseStatus,
    CredentialType,
    JobStage,
    JobStatus,
    TranscriptSource,
    ValidationStatus,
)
from app.models.schedule import ProcessingJob
from app.providers.base import BaseBYOKLLMProvider, ModelInfo, ProviderValidationResult
from app.providers.youtube import YouTubeError, YouTubeProvider
from app.services.byok.rotation import (
    ROTATION_ACTION_URL,
    ROTATION_REMINDER_KIND,
    build_rotation_dedupe_key,
    compute_rotation_status,
    process_due_rotation_reminders,
)
from app.services.byok.service import BYOKService, BYOKSetupRequiredError
from app.services.llm.provider import LLMError, LLMResult, TokenUsage
from app.services.pipeline.types import (
    ChunkOutline,
    LessonNote,
    NoteKeyTerm,
    QuizDraft,
    QuizQuestionCandidate,
    RawSubtopic,
    RawTopic,
    ReconciledOutline,
)
from app.workers.job_worker import run_job
from app.workers.video_mode import resolve_video_llm
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

T = TypeVar("T", bound=BaseModel)

TEST_MASTER_KEY = generate_encryption_key()
FAKE_YT_KEY = "AIzaSyLifecycleYouTubeSecret12345678"
FAKE_GEMINI_KEY = "AIzaSyLifecycleGeminiSecret87654321"
FAKE_GEMINI_KEY_V2 = "AIzaSyLifecycleGeminiRotated99887766"
FAKE_GROQ_KEY = "gsk_LifecycleGroqSecretValue11223344"
FAKE_PLATFORM_KEY = "AIzaSyPlatformSecretMUSTNEVERLEAK00"
FAKE_PLATFORM_ANTHROPIC = "sk-ant-PlatformSecretMUSTNEVERLEAK0"


class _StubLLM(BaseBYOKLLMProvider):
    def __init__(self, slug: str, model: str) -> None:
        self.provider_slug = slug
        self._model = model
        self.calls = 0

    @property
    def model_name(self) -> str:
        return self._model

    async def validate_connection(self) -> ProviderValidationResult:
        return ProviderValidationResult(
            ok=True,
            status=ValidationStatus.VALID,
            message="ok",
            available_models=[ModelInfo(id=self._model, display_name=self._model)],
        )

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(id=self._model, display_name=self._model)]

    async def generate(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        return await self.generate_text(
            prompt, system=system, max_tokens=max_tokens, temperature=temperature
        )

    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        self.calls += 1
        return LLMResult(
            value="ok",
            model=self._model,
            usage=TokenUsage(input_tokens=10, output_tokens=5),
        )

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        self.calls += 1
        usage = TokenUsage(input_tokens=12, output_tokens=20)
        if schema is ChunkOutline:
            val: BaseModel = ChunkOutline(
                chunk_index=0,
                topics=[
                    RawTopic(
                        title="Matrices",
                        summary="Intro to matrices.",
                        start_seconds=0.0,
                        end_seconds=300.0,
                        subtopics=[
                            RawSubtopic(title="Basics", start_seconds=0.0, end_seconds=300.0)
                        ],
                    )
                ],
            )
        elif schema is ReconciledOutline:
            val = ReconciledOutline(
                course_summary="Matrices course.",
                topics=[
                    RawTopic(
                        title="Matrices",
                        summary="Intro to matrices.",
                        start_seconds=0.0,
                        end_seconds=300.0,
                        subtopics=[
                            RawSubtopic(title="Basics", start_seconds=0.0, end_seconds=300.0)
                        ],
                    )
                ],
            )
        elif schema is LessonNote:
            val = LessonNote(
                title="Matrices Notes",
                summary="Matrices transform vectors.",
                key_points=["Matrices transform vectors."],
                key_terms=[
                    NoteKeyTerm(
                        term="Matrix",
                        definition="Rectangular array of numbers.",
                        timestamp_seconds=0.0,
                    )
                ],
                recap="Review matrix multiplication.",
            )
        elif schema is QuizDraft:
            val = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="What does a matrix do?",
                        options=["Transforms vectors", "Boils water", "Prints pages", "None"],
                        correct_index=0,
                        explanation="Matrices represent linear transformations on vectors.",
                        evidence_quote="Matrices transform vectors",
                        evidence_timestamp=0.0,
                    )
                ]
            )
        else:
            raise AssertionError(f"Unexpected schema {schema}")
        return LLMResult(value=schema.model_validate(val), model=self._model, usage=usage)

    async def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        self.calls += 1
        yield "ok"


def _make_settings(
    db_path: Path,
    *,
    environment: str = "test",
    encryption_key: str | None = TEST_MASTER_KEY,
    platform_api_keys_enabled: bool = False,
) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment=environment,
        cookie_secure=environment == "production",
        database_url=f"sqlite:///{db_path.as_posix()}",
        jwt_secret="lifecycle-test-jwt-secret-at-least-32-chars!",
        byok_encryption_key=encryption_key,
        byok_enforce_setup=True,
        platform_api_keys_enabled=platform_api_keys_enabled,
        byok_rotation_reminder_days=90,
        gemini_api_key=FAKE_PLATFORM_KEY,
        youtube_api_key=FAKE_PLATFORM_KEY,
        anthropic_api_key=FAKE_PLATFORM_ANTHROPIC,
        rate_limit_auth="100/minute",
        rate_limit_ai="100/minute",
        rate_limit_default="500/minute",
    )


@pytest.fixture()
def env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Settings]]:
    db_path = tmp_path / "lifecycle.db"
    settings = _make_settings(db_path)
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)
    app = create_app(settings)

    def _override_db() -> Generator[Session]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    limiter.reset()

    with TestClient(app) as client:
        yield client, factory, settings

    app.dependency_overrides.clear()
    engine.dispose()


def _signup(client: TestClient, email: str) -> tuple[dict[str, str], UUID]:
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": email.split("@")[0],
            "timezone": "UTC",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, UUID(data["user"]["id"])


def _seed_course_and_job(
    db: Session,
    user_id: UUID,
    *,
    video_id_str: str = "mat12345678",
) -> tuple[UUID, UUID]:
    v = Video(
        user_id=user_id,
        youtube_video_id=video_id_str,
        source_url=f"https://www.youtube.com/watch?v={video_id_str}",
        title="Matrices 101",
        duration_seconds=300,
    )
    db.add(v)
    db.flush()
    c = Course(
        user_id=user_id,
        source_type=CourseSourceType.VIDEO,
        source_url=v.source_url,
        title="Matrices 101",
        status=CourseStatus.PENDING,
        total_duration_seconds=300,
    )
    db.add(c)
    db.flush()
    db.add(CourseVideo(user_id=user_id, course_id=c.id, video_id=v.id, position=0))
    db.add(
        Transcript(
            user_id=user_id,
            video_id=v.id,
            source=TranscriptSource.UPLOAD_SRT,
            language="en",
            has_timestamps=True,
            content_hash=f"hash-{video_id_str}",
            raw_text="Matrices transform vectors.",
            segments=[
                {
                    "index": 0,
                    "text": "Matrices transform vectors.",
                    "start_seconds": 0.0,
                    "end_seconds": 300.0,
                }
            ],
            word_count=3,
        )
    )
    job = ProcessingJob(
        user_id=user_id,
        course_id=c.id,
        stage=JobStage.QUEUED,
        status=JobStatus.QUEUED,
    )
    db.add(job)
    db.commit()
    return c.id, job.id


# ---------------------------------------------------------------------------
# 1. Credential storage, encryption, replacement & deletion
# ---------------------------------------------------------------------------


def test_credential_encryption_nonce_aad_replacement_and_no_leaks(
    env: tuple[TestClient, sessionmaker[Session], Settings],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, factory, settings = env
    caplog.set_level(logging.DEBUG)
    hdr_a, user_a = _signup(client, "alice-lifecycle@example.com")
    _hdr_b, user_b = _signup(client, "bob-lifecycle@example.com")

    # Save Gemini credential via API
    r1 = client.post(
        "/api/v1/byok/credentials",
        json={"provider": "gemini", "credential_type": "llm", "api_key": FAKE_GEMINI_KEY},
        headers=hdr_a,
    )
    assert r1.status_code == 201, r1.text
    assert FAKE_GEMINI_KEY not in r1.text
    cred_id = UUID(r1.json()["id"])
    assert r1.json()["last_rotated_at"] is not None
    assert r1.json()["last_used_at"] is None
    assert r1.json()["age_days"] == 0
    assert r1.json()["rotation_due"] is False

    # Confirm ciphertext format, uniqueness of nonce, and AAD cross-user rejection
    with factory() as db:
        row = db.scalar(select(UserProviderCredential).where(UserProviderCredential.id == cred_id))
        assert row is not None
        assert row.encrypted_api_key.startswith("v1:")
        assert FAKE_GEMINI_KEY not in row.encrypted_api_key
        ct_v1 = row.encrypted_api_key

        aad_a = build_aad(str(user_a), "gemini", "llm")
        aad_b = build_aad(str(user_b), "gemini", "llm")
        assert decrypt_secret(ct_v1, aad=aad_a, master_key=TEST_MASTER_KEY) == FAKE_GEMINI_KEY
        with pytest.raises(EncryptionError):
            decrypt_secret(ct_v1, aad=aad_b, master_key=TEST_MASTER_KEY)

        ct_dup = encrypt_secret(FAKE_GEMINI_KEY, aad=aad_a, master_key=TEST_MASTER_KEY)
        assert ct_dup != ct_v1  # fresh random nonce per encryption

        # Backdate credential to 95 days ago and generate a rotation reminder
        old_time = datetime.now(UTC) - timedelta(days=95)
        row.created_at = old_time
        row.last_rotated_at = old_time
        db.commit()

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        assert process_due_rotation_reminders(factory) == 1

    # Confirm notification exists before replacement
    assert len(client.get("/api/v1/byok/notifications", headers=hdr_a).json()) == 1

    # Replace API key -> overwrites ciphertext, resets timestamps, dismisses notifications
    r2 = client.patch(
        f"/api/v1/byok/credentials/{cred_id}",
        json={"api_key": FAKE_GEMINI_KEY_V2},
        headers=hdr_a,
    )
    assert r2.status_code == 200, r2.text
    assert FAKE_GEMINI_KEY not in r2.text
    assert FAKE_GEMINI_KEY_V2 not in r2.text
    assert r2.json()["last_rotation_reminder_at"] is None
    assert r2.json()["rotation_reminder_dismissed_at"] is None
    assert r2.json()["age_days"] == 0
    assert r2.json()["rotation_due"] is False

    with factory() as db:
        row2 = db.scalar(select(UserProviderCredential).where(UserProviderCredential.id == cred_id))
        assert row2 is not None
        assert row2.encrypted_api_key != ct_v1
        assert FAKE_GEMINI_KEY_V2 not in row2.encrypted_api_key
        aad_a = build_aad(str(user_a), "gemini", "llm")
        assert (
            decrypt_secret(row2.encrypted_api_key, aad=aad_a, master_key=TEST_MASTER_KEY)
            == FAKE_GEMINI_KEY_V2
        )

    assert client.get("/api/v1/byok/notifications", headers=hdr_a).json() == []
    assert FAKE_GEMINI_KEY not in caplog.text
    assert FAKE_GEMINI_KEY_V2 not in caplog.text


# ---------------------------------------------------------------------------
# 2. Startup validation
# ---------------------------------------------------------------------------


def test_validate_master_key_on_startup(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    prod_missing = _make_settings(tmp_path / "p1.db", environment="production", encryption_key="")
    with pytest.raises(ServiceDisabledError) as exc_missing:
        validate_master_key_on_startup(prod_missing)
    assert exc_missing.value.code == "byok_encryption_key_missing"

    prod_invalid = _make_settings(
        tmp_path / "p2.db", environment="production", encryption_key="not-a-valid-32-byte-key"
    )
    with pytest.raises(ServiceDisabledError) as exc_invalid:
        validate_master_key_on_startup(prod_invalid)
    assert exc_invalid.value.code == "byok_encryption_key_invalid"

    prod_valid = _make_settings(
        tmp_path / "p3.db", environment="production", encryption_key=generate_encryption_key()
    )
    assert validate_master_key_on_startup(prod_valid) is True

    # Non-production logs a warning and returns False instead of crashing
    dev_missing = _make_settings(tmp_path / "d1.db", environment="development", encryption_key="")
    with caplog.at_level(logging.WARNING, logger="app.core.crypto"):
        assert validate_master_key_on_startup(dev_missing) is False
    assert "byok_encryption_key_missing" in caplog.text


# ---------------------------------------------------------------------------
# 3. 90-day rotation reminders (boundaries, idempotency, dismiss, mark-rotated,
#    multi-provider independence, deletion cascade, never auto-deleted)
# ---------------------------------------------------------------------------


def test_rotation_reminders_full_lifecycle(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, settings = env
    hdr, user_id = _signup(client, "rotate-lifecycle@example.com")

    base_time = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    with factory() as db:
        svc = BYOKService(db, settings=settings)
        gem = svc.upsert_credential(
            user_id,
            provider="gemini",
            credential_type=CredentialType.LLM,
            api_key=FAKE_GEMINI_KEY,
        )
        groq = svc.upsert_credential(
            user_id,
            provider="groq",
            credential_type=CredentialType.LLM,
            api_key=FAKE_GROQ_KEY,
        )
        gem.created_at = base_time
        gem.last_rotated_at = base_time
        groq.created_at = base_time + timedelta(days=30)
        groq.last_rotated_at = base_time + timedelta(days=30)
        db.commit()
        gem_id = gem.id
        groq_id = groq.id

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        # Day 89: NOT eligible yet
        day_89 = base_time + timedelta(days=89)
        assert process_due_rotation_reminders(factory, now=day_89) == 0
        with factory() as db:
            gem_row = db.get(UserProviderCredential, gem_id)
            assert gem_row is not None
            age, due, _next_due = compute_rotation_status(gem_row, now=day_89, reminder_days=90)
            assert age == 89
            assert due is False

        # Day 90: Gemini becomes eligible; Groq is only 60 days old (independent!)
        day_90 = base_time + timedelta(days=90)
        assert process_due_rotation_reminders(factory, now=day_90) == 1

        # Repeated scheduler runs MUST NOT create duplicate notifications
        assert process_due_rotation_reminders(factory, now=day_90) == 0
        assert process_due_rotation_reminders(factory, now=day_90 + timedelta(hours=5)) == 0

    notifs = client.get("/api/v1/byok/notifications", headers=hdr).json()
    assert len(notifs) == 1
    n = notifs[0]
    assert n["kind"] == ROTATION_REMINDER_KIND
    assert n["provider"] == "gemini"
    assert "Google Gemini" in n["message"]
    assert "API Provider Settings" in n["message"]
    assert n["action_url"] == ROTATION_ACTION_URL
    assert FAKE_GEMINI_KEY not in n["message"]

    # Verify dedupe_key format directly in DB
    with factory() as db:
        n_row = db.scalar(select(UserNotification).where(UserNotification.id == UUID(n["id"])))
        assert n_row is not None
        assert n_row.dedupe_key == build_rotation_dedupe_key(gem_id, base_time, 90)
        # Credential remains active even after 90+ days — never auto-deleted!
        gem_row = db.get(UserProviderCredential, gem_id)
        assert gem_row is not None
        assert gem_row.is_active is True

    # Dismissing reminder hides it and sets rotation_reminder_dismissed_at
    dismiss_resp = client.post(
        f"/api/v1/byok/credentials/{gem_id}/dismiss-reminder",
        headers=hdr,
    )
    assert dismiss_resp.status_code == 200, dismiss_resp.text
    assert dismiss_resp.json()["rotation_reminder_dismissed_at"] is not None
    assert dismiss_resp.json()["rotation_due"] is False
    assert client.get("/api/v1/byok/notifications", headers=hdr).json() == []

    # Day 120: Groq now reaches 90 days; Gemini stays dismissed & active!
    day_120 = base_time + timedelta(days=120)
    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        assert process_due_rotation_reminders(factory, now=day_120) == 1

    notifs_120 = client.get("/api/v1/byok/notifications", headers=hdr).json()
    assert len(notifs_120) == 1
    assert notifs_120[0]["provider"] == "groq"
    assert "Groq" in notifs_120[0]["message"]

    # mark-rotated resets last_rotated_at, clears reminder timestamps, dismisses notification
    rotated_resp = client.post(
        f"/api/v1/byok/credentials/{groq_id}/mark-rotated",
        headers=hdr,
    )
    assert rotated_resp.status_code == 200, rotated_resp.text
    assert rotated_resp.json()["last_rotation_reminder_at"] is None
    assert rotated_resp.json()["rotation_reminder_dismissed_at"] is None
    assert rotated_resp.json()["rotation_due"] is False
    assert rotated_resp.json()["age_days"] == 0
    assert client.get("/api/v1/byok/notifications", headers=hdr).json() == []

    # Also test notification-level dismiss and deletion cascade
    with factory() as db:
        groq_row = db.get(UserProviderCredential, groq_id)
        assert groq_row is not None
        groq_row.created_at = base_time
        groq_row.last_rotated_at = base_time
        db.commit()

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        assert process_due_rotation_reminders(factory, now=day_90) == 1

    active_groq_notifs = client.get("/api/v1/byok/notifications", headers=hdr).json()
    assert len(active_groq_notifs) == 1
    notif_dismiss = client.post(
        f"/api/v1/byok/notifications/{active_groq_notifs[0]['id']}/dismiss",
        headers=hdr,
    )
    assert notif_dismiss.status_code == 200, notif_dismiss.text
    assert notif_dismiss.json()["dismissed_at"] is not None
    assert client.get("/api/v1/byok/notifications", headers=hdr).json() == []

    # Recreate active notification for a fresh rotation cycle and verify delete cascades it
    re_base = base_time - timedelta(days=5)
    with factory() as db:
        groq_row = db.get(UserProviderCredential, groq_id)
        assert groq_row is not None
        groq_row.created_at = re_base
        groq_row.last_rotated_at = re_base
        groq_row.last_rotation_reminder_at = None
        groq_row.rotation_reminder_dismissed_at = None
        db.commit()

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        assert process_due_rotation_reminders(factory, now=re_base + timedelta(days=90)) == 1

    assert len(client.get("/api/v1/byok/notifications", headers=hdr).json()) == 1
    del_resp = client.delete(f"/api/v1/byok/credentials/{groq_id}", headers=hdr)
    assert del_resp.status_code == 200
    assert client.get("/api/v1/byok/notifications", headers=hdr).json() == []
    with factory() as db:
        remaining = list(
            db.scalars(select(UserNotification).where(UserNotification.credential_id == groq_id))
        )
        assert remaining == []

    # Deleted credential must NOT generate reminders on subsequent scheduler runs
    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        assert process_due_rotation_reminders(factory, now=day_120 + timedelta(days=30)) == 0


# ---------------------------------------------------------------------------
# 4. Platform keys flag enforcement
# ---------------------------------------------------------------------------


def test_platform_api_keys_disabled_by_default_and_never_fallback(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    assert Settings(_env_file=None).platform_api_keys_enabled is False  # type: ignore[call-arg]

    client, factory, settings = env
    _hdr, user_id = _signup(client, "noplatform-lifecycle@example.com")

    # /api/health/config never exposes or reports platform keys as active when flag is false
    cfg_resp = client.get("/api/health/config")
    assert cfg_resp.status_code == 200
    cfg_data = cfg_resp.json()
    assert cfg_data["platform_api_keys_enabled"] is False
    assert cfg_data["byok_only"] is True
    assert cfg_data["integrations"]["llm_configured"] is False
    assert cfg_data["integrations"]["gemini_configured"] is False
    assert cfg_data["integrations"]["anthropic_configured"] is False
    assert cfg_data["integrations"]["youtube_configured"] is False
    assert FAKE_PLATFORM_KEY not in cfg_resp.text
    assert FAKE_PLATFORM_ANTHROPIC not in cfg_resp.text

    # resolve_youtube_provider & resolve_llm_provider refuse to fall back to platform keys
    with factory() as db:
        svc = BYOKService(db, settings=settings)
        with pytest.raises(BYOKSetupRequiredError) as exc_yt:
            svc.resolve_youtube_provider(user_id)
        assert exc_yt.value.code == "byok_youtube_required"

        with pytest.raises(BYOKSetupRequiredError) as exc_llm:
            svc.resolve_llm_provider(user_id)
        assert exc_llm.value.code == "byok_llm_required"

        status = svc.get_setup_status(user_id)
        assert status.platform_api_keys_enabled is False

    # resolve_video_llm refuses global env keys when platform_api_keys_enabled is False
    with patch("app.workers.video_mode.get_settings", return_value=settings):
        with pytest.raises(LLMError) as exc_vid:
            resolve_video_llm(None)
        assert exc_vid.value.code == "byok_llm_required"


# ---------------------------------------------------------------------------
# 5. Worker security, last_used_at tracking, deletion blocks job, Alembic
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_security_last_used_at_and_no_secret_leakage(tmp_path: Path) -> None:
    db_path = tmp_path / "worker_sec.db"
    settings = _make_settings(db_path)
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)

    with factory() as db:
        user = User(email="wsec-lifecycle@example.com", password_hash="hash", display_name="WSec")
        db.add(user)
        db.flush()
        svc = BYOKService(db, settings=settings)
        yt = svc.upsert_credential(
            user.id,
            provider="youtube",
            credential_type=CredentialType.YOUTUBE,
            api_key=FAKE_YT_KEY,
        )
        yt.validation_status = ValidationStatus.VALID
        prim = svc.upsert_credential(
            user.id,
            provider="gemini",
            credential_type=CredentialType.LLM,
            api_key=FAKE_GEMINI_KEY,
        )
        prim.validation_status = ValidationStatus.VALID
        svc.update_ai_config(
            user.id,
            primary_provider_id=prim.id,
            primary_model="gemini-2.5-flash",
            fallback_enabled=False,
        )
        assert yt.last_used_at is None
        assert prim.last_used_at is None

        # Resolving YouTube provider alone must NOT touch last_used_at
        mock_transport_ok = httpx.MockTransport(
            lambda _req: httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "mat12345678",
                            "snippet": {
                                "title": "Matrices 101",
                                "description": "Intro",
                                "channelTitle": "MathLab",
                            },
                            "contentDetails": {"duration": "PT5M"},
                            "status": {"uploadStatus": "processed", "privacyStatus": "public"},
                        }
                    ]
                },
            )
        )
        yt_client_http = httpx.AsyncClient(transport=mock_transport_ok)
        yt_provider = BYOKService(
            db, settings=settings, http_client=yt_client_http
        ).resolve_youtube_provider(user.id)
        db.commit()
        db.refresh(yt)
        assert yt.last_used_at is None

        # Actually executing a YouTube call updates last_used_at
        await yt_provider.get_video("mat12345678")
        await yt_client_http.aclose()
        db.commit()
        db.refresh(yt)
        assert yt.last_used_at is not None

        course_id, job_id = _seed_course_and_job(db, user.id)
        user_id = user.id
        prim_id = prim.id

    stub = _StubLLM("gemini", "gemini-2.5-flash")
    with (
        patch("app.services.byok.service.get_settings", return_value=settings),
        patch("app.services.byok.service.create_byok_llm_provider", return_value=stub),
    ):
        done = await run_job(job_id, session_factory=factory)
        assert done is not None
        assert done.status == JobStatus.COMPLETED, done.error_detail
        assert FAKE_GEMINI_KEY not in str(done.checkpoint_data or "")
        assert FAKE_YT_KEY not in str(done.checkpoint_data or "")
        assert FAKE_GEMINI_KEY not in str(done.error_detail or "")
        assert FAKE_YT_KEY not in str(done.error_detail or "")

    with factory() as db:
        prim_after = db.get(UserProviderCredential, prim_id)
        assert prim_after is not None
        assert prim_after.last_used_at is not None

        logs = list(db.scalars(select(AIUsageLog).where(AIUsageLog.user_id == user_id)))
        assert len(logs) >= 1
        for log in logs:
            assert FAKE_GEMINI_KEY not in str(log.error_code or "")
            assert FAKE_GEMINI_KEY not in log.provider
            assert FAKE_GEMINI_KEY not in log.model

        # Delete credential and confirm future job cannot run
        BYOKService(db, settings=settings).delete_credential(user_id, prim_id)
        job2 = ProcessingJob(
            user_id=user_id,
            course_id=course_id,
            stage=JobStage.QUEUED,
            status=JobStatus.QUEUED,
        )
        db.add(job2)
        db.commit()
        job2_id = job2.id

    with patch("app.services.byok.service.get_settings", return_value=settings):
        failed = await run_job(job2_id, session_factory=factory)
        assert failed is not None
        assert failed.status == JobStatus.FAILED
        assert failed.error_code == "byok_llm_required"
        assert FAKE_GEMINI_KEY not in str(failed.error_detail or "")
        assert FAKE_GEMINI_KEY not in str(failed.checkpoint_data or "")

    engine.dispose()


def test_alembic_0001_0002_0003_roundtrip_on_sqlite(tmp_path: Path) -> None:
    db_path = tmp_path / "alembic_lifecycle.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()

    command.upgrade(cfg, "0001_initial_schema")
    command.upgrade(cfg, "0002_byok_credentials")
    command.upgrade(cfg, "0003_byok_rotation_lifecycle")

    engine = create_db_engine(db_url)
    insp = inspect(engine)
    cred_cols = {c["name"] for c in insp.get_columns("user_provider_credentials")}
    assert {
        "last_used_at",
        "last_rotated_at",
        "last_rotation_reminder_at",
        "rotation_reminder_dismissed_at",
    }.issubset(cred_cols)
    assert "user_notifications" in insp.get_table_names()
    engine.dispose()

    command.downgrade(cfg, "0002_byok_credentials")
    engine = create_db_engine(db_url)
    insp = inspect(engine)
    assert "user_notifications" not in insp.get_table_names()
    cred_cols_after_down = {c["name"] for c in insp.get_columns("user_provider_credentials")}
    assert "last_rotated_at" not in cred_cols_after_down
    engine.dispose()

    command.upgrade(cfg, "0003_byok_rotation_lifecycle")
    engine = create_db_engine(db_url)
    assert "user_notifications" in inspect(engine).get_table_names()
    engine.dispose()


# ---------------------------------------------------------------------------
# 6. Strict last_validated_at, last_used_at, last_rotated_at, invalid retention
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_last_validated_at_only_on_success_and_invalid_key_retained(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "validation_strict.db"
    settings = _make_settings(db_path)
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)

    with factory() as db:
        user = User(email="val-strict@example.com", password_hash="hash", display_name="Val")
        db.add(user)
        db.flush()
        svc = BYOKService(db, settings=settings)
        cred = svc.upsert_credential(
            user.id,
            provider="youtube",
            credential_type=CredentialType.YOUTUBE,
            api_key=FAKE_YT_KEY,
        )
        db.commit()
        cred_id = cred.id
        user_id = user.id
        initial_rotated_at = cred.last_rotated_at
        assert cred.last_validated_at is None
        assert initial_rotated_at is not None

    # 1) First validation fails -> last_validated_at stays None, key retained & sanitized
    fail_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            400,
            json={
                "error": {
                    "message": f"API key not valid: {FAKE_YT_KEY}",
                    "errors": [{"reason": "keyInvalid"}],
                }
            },
        )
    )
    async with httpx.AsyncClient(transport=fail_transport) as http_client:
        with factory() as db:
            saved, result = await BYOKService(
                db, settings=settings, http_client=http_client
            ).validate_credential(user_id, cred_id)
            db.commit()
            assert result.ok is False
            assert saved.validation_status == ValidationStatus.INVALID
            assert saved.last_validated_at is None
            assert saved.last_validation_error is not None
            assert FAKE_YT_KEY not in saved.last_validation_error
            assert saved.is_active is True  # retained until explicit user delete
            assert saved.last_rotated_at == initial_rotated_at

    # 2) Validation succeeds -> last_validated_at updated, error cleared
    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"items": [{"id": "dQw4w9WgXcQ"}]})
    )
    async with httpx.AsyncClient(transport=ok_transport) as http_client:
        with factory() as db:
            saved, result = await BYOKService(
                db, settings=settings, http_client=http_client
            ).validate_credential(user_id, cred_id)
            db.commit()
            assert result.ok is True
            assert saved.validation_status == ValidationStatus.VALID
            assert saved.last_validated_at is not None
            assert saved.last_validation_error is None
            first_success_at = saved.last_validated_at
            assert saved.last_rotated_at == initial_rotated_at

    # 3) Later re-validation fails -> previous successful last_validated_at preserved!
    quota_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            403,
            json={
                "error": {
                    "message": f"Quota exceeded for key {FAKE_YT_KEY}",
                    "errors": [{"reason": "quotaExceeded"}],
                }
            },
        )
    )
    async with httpx.AsyncClient(transport=quota_transport) as http_client:
        with factory() as db:
            saved, result = await BYOKService(
                db, settings=settings, http_client=http_client
            ).validate_credential(user_id, cred_id)
            db.commit()
            assert result.ok is False
            assert saved.validation_status == ValidationStatus.QUOTA_EXCEEDED
            assert saved.last_validated_at == first_success_at
            assert saved.last_validation_error is not None
            assert FAKE_YT_KEY not in saved.last_validation_error
            assert saved.is_active is True
            assert saved.last_rotated_at == initial_rotated_at

    # Invalid credential remains listed until explicitly deleted
    with factory() as db:
        creds = BYOKService(db, settings=settings).list_credentials(user_id)
        assert len(creds) == 1
        assert creds[0].id == cred_id

    engine.dispose()


@pytest.mark.asyncio
async def test_last_used_at_strict_and_courses_persistence(
    env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, settings = env
    hdr, user_id = _signup(client, "yt-used@example.com")

    with factory() as db:
        svc = BYOKService(db, settings=settings)
        yt = svc.upsert_credential(
            user_id,
            provider="youtube",
            credential_type=CredentialType.YOUTUBE,
            api_key=FAKE_YT_KEY,
        )
        yt.validation_status = ValidationStatus.VALID
        db.commit()
        yt_id = yt.id

    # A) Resolve alone does NOT update last_used_at
    with factory() as db:
        _ = BYOKService(db, settings=settings).resolve_youtube_provider(user_id)
        db.commit()
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is None

    # B) Failed YouTube call does NOT update last_used_at
    err_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            403, json={"error": {"message": "forbidden", "errors": [{"reason": "keyInvalid"}]}}
        )
    )
    async with httpx.AsyncClient(transport=err_transport) as http_client:
        with factory() as db:
            yt_prov = BYOKService(
                db, settings=settings, http_client=http_client
            ).resolve_youtube_provider(user_id)
            with pytest.raises(YouTubeError):
                await yt_prov.get_video("abc12345678")
            db.commit()
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is None

    # C) Closed resolving session (like background worker) still persists last_used_at on call
    ok_video_resp = {
        "items": [
            {
                "id": "abc12345678",
                "snippet": {
                    "title": "Sample Video",
                    "description": "Desc",
                    "channelTitle": "Chan",
                },
                "contentDetails": {"duration": "PT3M"},
                "status": {"uploadStatus": "processed", "privacyStatus": "public"},
            }
        ]
    }
    ok_transport = httpx.MockTransport(lambda _req: httpx.Response(200, json=ok_video_resp))
    async with httpx.AsyncClient(transport=ok_transport) as http_client:
        with factory() as db:
            yt_prov = BYOKService(
                db, settings=settings, http_client=http_client
            ).resolve_youtube_provider(user_id)
        # Session is now closed!
        await yt_prov.get_video("abc12345678")
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is not None
        first_used = row.last_used_at
        # Reset for HTTP route persistence check
        row.last_used_at = None
        db.commit()
        assert first_used is not None

    # D) POST /api/v1/courses/preview persists last_used_at via db.commit()
    async def _fake_get_video(self: YouTubeProvider, video_id: str):
        from app.services.youtube.client import VideoMetadata

        if self._on_used is not None:
            self._on_used()
        return VideoMetadata(
            video_id=video_id,
            title="Previewed Video",
            description="Desc",
            channel_title="Chan",
            duration_seconds=300,
        )

    with patch.object(YouTubeProvider, "get_video", _fake_get_video):
        preview_resp = client.post(
            "/api/v1/courses/preview",
            json={"source_url": "https://www.youtube.com/watch?v=abc12345678"},
            headers=hdr,
        )
    assert preview_resp.status_code == 200, preview_resp.text
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is not None

    # E) POST /api/v1/courses failing with YouTubeError does NOT update last_used_at
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        row.last_used_at = None
        db.commit()

    async def _fail_get_video(self: YouTubeProvider, video_id: str):
        raise YouTubeError("boom")

    with (
        patch.object(YouTubeProvider, "get_video", _fail_get_video),
        patch.object(
            BYOKService,
            "require_setup_complete",
            return_value=None,
        ),
    ):
        fail_resp = client.post(
            "/api/v1/courses",
            json={"source_url": "https://www.youtube.com/watch?v=abc12345678"},
            headers=hdr,
        )
    assert fail_resp.status_code >= 400
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is None

    # F) POST /api/v1/courses with invalid_start_time AFTER get_video persists last_used_at
    with (
        patch.object(YouTubeProvider, "get_video", _fake_get_video),
        patch.object(
            BYOKService,
            "require_setup_complete",
            return_value=None,
        ),
    ):
        bad_start = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=abc12345678",
                "start_time_seconds": 9999,
            },
            headers=hdr,
        )
    assert bad_start.status_code == 422
    with factory() as db:
        row = db.get(UserProviderCredential, yt_id)
        assert row is not None
        assert row.last_used_at is not None


@pytest.mark.asyncio
async def test_last_rotated_at_only_updates_on_create_replace_or_mark_rotated(
    env: tuple[TestClient, sessionmaker[Session], Settings],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, factory, _settings = env
    caplog.set_level(logging.DEBUG)
    hdr, _user_id = _signup(client, "rotated-strict@example.com")

    created = client.post(
        "/api/v1/byok/credentials",
        json={"provider": "gemini", "credential_type": "llm", "api_key": FAKE_GEMINI_KEY},
        headers=hdr,
    )
    assert created.status_code == 201, created.text
    cred_id = created.json()["id"]
    t0 = created.json()["last_rotated_at"]
    assert t0 is not None

    # Backdate last_rotated_at so any unintended update is immediately detectable
    past = datetime(2026, 1, 10, 8, 0, tzinfo=UTC)
    with factory() as db:
        row = db.get(UserProviderCredential, UUID(cred_id))
        assert row is not None
        row.last_rotated_at = past
        db.commit()

    # Label update must NOT change last_rotated_at
    r_label = client.patch(
        f"/api/v1/byok/credentials/{cred_id}",
        json={"display_label": "Primary Work Key"},
        headers=hdr,
    )
    assert r_label.status_code == 200
    assert datetime.fromisoformat(r_label.json()["last_rotated_at"]).replace(tzinfo=UTC) == past

    # Active toggle off/on must NOT change last_rotated_at
    r_off = client.patch(
        f"/api/v1/byok/credentials/{cred_id}", json={"is_active": False}, headers=hdr
    )
    assert r_off.status_code == 200
    assert datetime.fromisoformat(r_off.json()["last_rotated_at"]).replace(tzinfo=UTC) == past

    r_on = client.patch(
        f"/api/v1/byok/credentials/{cred_id}", json={"is_active": True}, headers=hdr
    )
    assert r_on.status_code == 200
    assert datetime.fromisoformat(r_on.json()["last_rotated_at"]).replace(tzinfo=UTC) == past

    # Failed validation must NOT change last_rotated_at
    with (
        patch(
            "app.services.byok.service.create_byok_llm_provider",
            return_value=_StubLLM("gemini", "gemini-2.5-flash"),
        ),
        patch.object(
            _StubLLM,
            "validate_connection",
            return_value=ProviderValidationResult(
                ok=False, status=ValidationStatus.INVALID, message=f"bad {FAKE_GEMINI_KEY}"
            ),
        ),
    ):
        r_val_fail = client.post(
            f"/api/v1/byok/credentials/{cred_id}/test", headers=hdr
        )
    assert r_val_fail.status_code == 200
    assert (
        datetime.fromisoformat(r_val_fail.json()["credential"]["last_rotated_at"]).replace(
            tzinfo=UTC
        )
        == past
    )
    assert r_val_fail.json()["credential"]["last_validated_at"] is None
    assert FAKE_GEMINI_KEY not in r_val_fail.text

    # Key replacement MUST update last_rotated_at and never expose old or new key
    r_rep = client.patch(
        f"/api/v1/byok/credentials/{cred_id}",
        json={"api_key": FAKE_GEMINI_KEY_V2},
        headers=hdr,
    )
    assert r_rep.status_code == 200
    t_rep = datetime.fromisoformat(r_rep.json()["last_rotated_at"]).replace(tzinfo=UTC)
    assert t_rep > past
    assert FAKE_GEMINI_KEY not in r_rep.text
    assert FAKE_GEMINI_KEY_V2 not in r_rep.text
    assert FAKE_GEMINI_KEY not in caplog.text
    assert FAKE_GEMINI_KEY_V2 not in caplog.text


# ---------------------------------------------------------------------------
# 7. Reminder reliability: overdue downtime, concurrent race, worker restart, UTC
# ---------------------------------------------------------------------------


def test_rotation_reminders_overdue_concurrency_restart_and_utc(tmp_path: Path) -> None:
    db_path = tmp_path / "reminders_reliability.db"
    settings = _make_settings(db_path)
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)

    now_utc = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
    overdue_120 = now_utc - timedelta(days=120)

    with factory() as db:
        user = User(email="race@example.com", password_hash="hash", display_name="Race")
        db.add(user)
        db.flush()
        svc = BYOKService(db, settings=settings)
        cred_a = svc.upsert_credential(
            user.id,
            provider="gemini",
            credential_type=CredentialType.LLM,
            api_key=FAKE_GEMINI_KEY,
        )
        cred_b = svc.upsert_credential(
            user.id,
            provider="groq",
            credential_type=CredentialType.LLM,
            api_key=FAKE_GROQ_KEY,
        )
        cred_a.created_at = overdue_120
        cred_a.last_rotated_at = overdue_120
        # Keep cred_b fresh until restart test
        cred_b.created_at = now_utc - timedelta(days=10)
        cred_b.last_rotated_at = now_utc - timedelta(days=10)
        db.commit()
        cred_a_id = cred_a.id
        cred_b_id = cred_b.id

        # Non-UTC input timezone normalized cleanly even on naive SQLite roundtrip
        ist_now = now_utc.astimezone(timezone(timedelta(hours=5, minutes=30)))
        age, due, next_due = compute_rotation_status(cred_a, now=ist_now, reminder_days=90)
        assert age == 120
        assert due is True
        assert next_due.tzinfo is not None
        assert next_due.utcoffset() == timedelta(0)

    # Race 2 threads against the SAME overdue credential on the file-backed SQLite DB
    barrier = threading.Barrier(2)
    results: list[int] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def _worker() -> None:
        try:
            barrier.wait(timeout=5)
            created = process_due_rotation_reminders(factory, now=now_utc, reminder_days=90)
            with lock:
                results.append(created)
        except BaseException as exc:  # pragma: no cover - captured for assertion
            with lock:
                errors.append(exc)

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        t1 = threading.Thread(target=_worker)
        t2 = threading.Thread(target=_worker)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)

    assert errors == [], f"Unexpected concurrency errors: {errors!r}"
    assert sum(results) == 1, f"Expected exactly 1 notification created, got {results!r}"

    with factory() as db:
        notifs = list(
            db.scalars(select(UserNotification).where(UserNotification.credential_id == cred_a_id))
        )
        assert len(notifs) == 1
        assert "120 days ago" in notifs[0].message

    # Simulate worker restart: dispose old engine, create a brand-new engine + sessionmaker
    engine.dispose()
    restarted_engine = create_db_engine(settings.database_url)
    restarted_factory = get_sessionmaker(restarted_engine)

    # Mark cred_b overdue while worker was down; cred_a is already reminded
    with restarted_factory() as db:
        row_b = db.get(UserProviderCredential, cred_b_id)
        assert row_b is not None
        row_b.created_at = overdue_120
        row_b.last_rotated_at = overdue_120
        db.commit()

    with patch("app.services.byok.rotation.get_settings", return_value=settings):
        created_after_restart = process_due_rotation_reminders(
            restarted_factory, now=now_utc, reminder_days=90
        )
    assert created_after_restart == 1

    with restarted_factory() as db:
        all_notifs = list(db.scalars(select(UserNotification)))
        assert len(all_notifs) == 2
        by_cred = {n.credential_id for n in all_notifs}
        assert by_cred == {cred_a_id, cred_b_id}

    restarted_engine.dispose()


# ---------------------------------------------------------------------------
# 8. Alembic 0002 -> 0003 -> 0002 -> 0003 data-preservation test
# ---------------------------------------------------------------------------


def test_alembic_0003_preserves_existing_0002_data(tmp_path: Path) -> None:
    db_path = tmp_path / "alembic_preserve.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()

    # Step 1: Migrate to 0002 and seed realistic existing data
    command.upgrade(cfg, "0002_byok_credentials")

    user_id = uuid4()
    cred_id = uuid4()
    ai_cfg_id = uuid4()
    log_id = uuid4()
    now_iso = "2026-01-15 10:00:00"
    aad = build_aad(str(user_id), "gemini", "llm")
    ciphertext = encrypt_secret(FAKE_GEMINI_KEY, aad=aad, master_key=TEST_MASTER_KEY)

    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO users (
                    id, email, password_hash, display_name,
                    is_active, is_verified, created_at, updated_at
                ) VALUES (
                    :id, :email, 'hashed-pw', 'Preserve User',
                    1, 0, :ts, :ts
                )
                """
            ),
            {"id": user_id.hex, "email": "preserve@example.com", "ts": now_iso},
        )
        conn.execute(
            text(
                """
                INSERT INTO user_provider_credentials (
                    id, user_id, provider, credential_type, display_label,
                    encrypted_api_key, key_hint, is_active, validation_status,
                    last_validated_at, created_at, updated_at
                ) VALUES (
                    :id, :uid, 'gemini', 'LLM', 'My Gemini',
                    :ct, 'AIza...4321', 1, 'VALID', :ts, :ts, :ts
                )
                """
            ),
            {"id": cred_id.hex, "uid": user_id.hex, "ct": ciphertext, "ts": now_iso},
        )
        conn.execute(
            text(
                """
                INSERT INTO user_ai_configs (
                    id, user_id, primary_provider_id, primary_model,
                    fallback_enabled, created_at, updated_at
                ) VALUES (
                    :id, :uid, :cid, 'gemini-2.5-flash', 1, :ts, :ts
                )
                """
            ),
            {"id": ai_cfg_id.hex, "uid": user_id.hex, "cid": cred_id.hex, "ts": now_iso},
        )
        conn.execute(
            text(
                """
                INSERT INTO ai_usage_logs (
                    id, user_id, provider, model, operation,
                    input_tokens, output_tokens, status, used_fallback, created_at
                ) VALUES (
                    :id, :uid, 'gemini', 'gemini-2.5-flash', 'generation',
                    100, 50, 'SUCCESS', 0, :ts
                )
                """
            ),
            {"id": log_id.hex, "uid": user_id.hex, "ts": now_iso},
        )
    engine.dispose()

    # Step 2: Upgrade to 0003 and verify all existing rows & ciphertext are intact
    command.upgrade(cfg, "0003_byok_rotation_lifecycle")

    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        user_row = conn.execute(
            text("SELECT email FROM users WHERE id = :id"), {"id": user_id.hex}
        ).fetchone()
        assert user_row is not None and user_row[0] == "preserve@example.com"

        cred_row = conn.execute(
            text(
                """
                SELECT encrypted_api_key, key_hint, validation_status,
                       last_used_at, last_rotated_at,
                       last_rotation_reminder_at, rotation_reminder_dismissed_at
                FROM user_provider_credentials WHERE id = :id
                """
            ),
            {"id": cred_id.hex},
        ).fetchone()
        assert cred_row is not None
        assert cred_row[0] == ciphertext
        assert decrypt_secret(cred_row[0], aad=aad, master_key=TEST_MASTER_KEY) == FAKE_GEMINI_KEY
        assert cred_row[1] == "AIza...4321"
        assert cred_row[2] == "VALID"
        assert cred_row[3:] == (None, None, None, None)

        cfg_row = conn.execute(
            text("SELECT primary_provider_id, primary_model FROM user_ai_configs WHERE id = :id"),
            {"id": ai_cfg_id.hex},
        ).fetchone()
        assert cfg_row is not None
        assert cfg_row[0] == cred_id.hex
        assert cfg_row[1] == "gemini-2.5-flash"

        log_row = conn.execute(
            text("SELECT input_tokens, output_tokens, status FROM ai_usage_logs WHERE id = :id"),
            {"id": log_id.hex},
        ).fetchone()
        assert log_row is not None
        assert log_row == (100, 50, "SUCCESS")

        # Seed a user_notifications row before downgrade
        notif_id = uuid4()
        conn.execute(
            text(
                """
                INSERT INTO user_notifications (
                    id, user_id, credential_id, kind, provider, title, message,
                    action_url, dedupe_key, is_read, created_at
                ) VALUES (
                    :id, :uid, :cid, 'api_key_rotation_reminder', 'gemini',
                    'Rotate key', 'Rotate message', '/settings/api-providers',
                    'rotation:test:key', 0, :ts
                )
                """
            ),
            {"id": notif_id.hex, "uid": user_id.hex, "cid": cred_id.hex, "ts": now_iso},
        )
    engine.dispose()

    # Step 3: Downgrade back to 0002 and confirm existing 0002 data is intact
    command.downgrade(cfg, "0002_byok_credentials")

    engine = create_db_engine(db_url)
    assert "user_notifications" not in inspect(engine).get_table_names()
    with engine.begin() as conn:
        assert (
            conn.execute(
                text("SELECT encrypted_api_key FROM user_provider_credentials WHERE id = :id"),
                {"id": cred_id.hex},
            ).scalar_one()
            == ciphertext
        )
        assert (
            conn.execute(
                text("SELECT primary_model FROM user_ai_configs WHERE id = :id"),
                {"id": ai_cfg_id.hex},
            ).scalar_one()
            == "gemini-2.5-flash"
        )
        assert (
            conn.execute(
                text("SELECT input_tokens FROM ai_usage_logs WHERE id = :id"),
                {"id": log_id.hex},
            ).scalar_one()
            == 100
        )
    engine.dispose()

    # Step 4: Upgrade back to 0003 and confirm schema + 0002 rows remain intact
    command.upgrade(cfg, "0003_byok_rotation_lifecycle")

    engine = create_db_engine(db_url)
    assert "user_notifications" in inspect(engine).get_table_names()
    with engine.begin() as conn:
        assert (
            conn.execute(
                text("SELECT encrypted_api_key FROM user_provider_credentials WHERE id = :id"),
                {"id": cred_id.hex},
            ).scalar_one()
            == ciphertext
        )
    engine.dispose()
