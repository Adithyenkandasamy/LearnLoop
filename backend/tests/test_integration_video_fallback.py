"""Tests for Gemini 59,999s offset limit and Tier 1 -> Tier 2 -> Tier 3 fallback chain."""

from __future__ import annotations

from collections.abc import AsyncIterator, Generator
from pathlib import Path
from typing import TypeVar
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import app.models  # noqa: F401
import pytest
from app.core.config import Settings, get_settings
from app.core.crypto import generate_encryption_key
from app.core.db import Base, create_db_engine, get_db, get_sessionmaker
from app.core.rate_limit import limiter
from app.main import create_app
from app.models.course import Course, CourseVideo, Video
from app.models.enums import (
    CourseSourceType,
    CourseStatus,
    CredentialType,
    JobStage,
    JobStatus,
    ValidationStatus,
)
from app.models.schedule import ProcessingJob
from app.services.byok.service import BYOKService
from app.services.llm.gemini import GEMINI_MAX_VIDEO_OFFSET_SECONDS, _build_video_part
from app.services.llm.provider import LLMProvider, LLMProviderError, LLMResult, TokenUsage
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
from app.services.transcripts.fallback import (
    attempt_video_content_fallback,
    slice_transcript_from_start,
)
from app.services.transcripts.provider import (
    TranscriptData,
    TranscriptError,
    TranscriptSegment,
    compute_transcript_hash,
)
from app.services.youtube.client import DeletedVideoError, PrivateVideoError
from app.workers.video_mode import run_gemini_video_course
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

T = TypeVar("T", bound=BaseModel)


class _StubLLM(LLMProvider):
    def __init__(self, *, fail_video_code: str | None = None) -> None:
        self.fail_video_code = fail_video_code
        self.video_calls = 0
        self.text_struct_calls = 0

    @property
    def model_name(self) -> str:
        return "stub-gemini"

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        self.text_struct_calls += 1
        if schema is ChunkOutline:
            val: BaseModel = ChunkOutline(
                chunk_index=0,
                topics=[
                    RawTopic(
                        title="Fallback Topic",
                        summary="From real fallback content.",
                        start_seconds=36900.0,
                        end_seconds=37500.0,
                        subtopics=[
                            RawSubtopic(
                                title="Fallback Sub", start_seconds=36900.0, end_seconds=37500.0
                            )
                        ],
                    )
                ],
            )
        elif schema is ReconciledOutline:
            val = ReconciledOutline(
                course_summary="Fallback outline.",
                topics=[
                    RawTopic(
                        title="Fallback Topic",
                        summary="From real fallback content.",
                        start_seconds=36900.0,
                        end_seconds=37500.0,
                        subtopics=[
                            RawSubtopic(
                                title="Fallback Sub", start_seconds=36900.0, end_seconds=37500.0
                            )
                        ],
                    )
                ],
            )
        elif schema is LessonNote:
            val = LessonNote(
                title="Fallback Notes",
                summary="Grounded in transcript.",
                key_points=["Real point"],
                key_terms=[
                    NoteKeyTerm(
                        term="Pytest", definition="Testing framework", timestamp_seconds=36910.0
                    )
                ],
                recap="Review pytest.",
            )
        elif schema is QuizDraft:
            val = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="What does pytest test?",
                        options=["Code behavior", "Weather"],
                        correct_index=0,
                        explanation="Pytest tests Python code.",
                        evidence_quote="writing pytest test cases for FastAPI login",
                        evidence_timestamp=36905.0,
                    )
                ]
            )
        else:
            raise AssertionError(f"Unexpected schema {schema}")
        return LLMResult(
            value=schema.model_validate(val.model_dump()),
            model=self.model_name,
            usage=TokenUsage(input_tokens=10, output_tokens=10),
        )

    async def generate_structured_from_video(
        self,
        schema: type[T],
        video_url: str,
        prompt: str,
        system: str | None = None,
        *,
        start_seconds: int | None = None,
        end_seconds: int | None = None,
        fps: float | None = None,
        max_tokens: int = 8192,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        self.video_calls += 1
        if self.fail_video_code:
            err = LLMProviderError(f"Rejected ({self.fail_video_code})")
            err.code = self.fail_video_code
            err.http_status = 422
            raise err
        return await self.generate_structured(schema, prompt, system, max_tokens=max_tokens)

    async def generate_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> LLMResult[str]:
        return LLMResult(value="OK", model=self.model_name)

    async def stream_text(
        self,
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        yield "OK"


class _FakeTxProvider:
    def __init__(self, result: TranscriptData | None = None, error: Exception | None = None):
        self._result = result
        self._error = error

    async def fetch(self, video_id: str, language: str = "en") -> TranscriptData:
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


class _FakeAudioFallback:
    def __init__(self, result: TranscriptData | None = None, error: Exception | None = None):
        self._result = result
        self._error = error

    async def transcribe(self, video_url: str, video_id: str) -> TranscriptData:
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


def _sample_transcript() -> TranscriptData:
    segs = [
        TranscriptSegment(0, "Earlier watched intro.", 0.0, 100.0),
        TranscriptSegment(
            1, "Now writing pytest test cases for FastAPI login.", 36900.0, 37500.0
        ),
    ]
    full = " ".join(s.text for s in segs)
    return TranscriptData(
        segments=segs,
        full_text=full,
        has_timestamps=True,
        language="en",
        source="unofficial",
        transcript_hash=compute_transcript_hash(full),
        duration_seconds=37500.0,
    )


def _seed_job(
    tmp_path: Path, *, duration_seconds: int = 68427, start_seconds: int = 36900
) -> tuple[sessionmaker[Session], UUID, UUID, UUID, UUID]:
    settings = Settings(
        environment="test",
        database_url=f"sqlite:///{(tmp_path / 'fb.db').as_posix()}",
        jwt_secret="fallback-test-secret-32-chars-min!!",
        llm_provider="gemini",
        gemini_api_key="test-key",
        enable_unofficial_transcripts=False,
    )
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    factory = get_sessionmaker(engine)
    from app.models.auth import User

    with factory() as db:
        user = User(
            email=f"fb-{uuid4().hex[:6]}@example.com",
            password_hash="hash",
            display_name="FB Learner",
        )
        db.add(user)
        db.flush()
        video = Video(
            user_id=user.id,
            youtube_video_id="0sOvCWFmrtA",
            source_url="https://www.youtube.com/watch?v=0sOvCWFmrtA",
            title="Python API Course",
            duration_seconds=duration_seconds,
        )
        db.add(video)
        db.flush()
        course = Course(
            user_id=user.id,
            source_type=CourseSourceType.VIDEO,
            source_url=video.source_url,
            title=video.title,
            status=CourseStatus.PROCESSING,
            total_duration_seconds=duration_seconds,
        )
        db.add(course)
        db.flush()
        db.add(CourseVideo(user_id=user.id, course_id=course.id, video_id=video.id, position=0))
        job = ProcessingJob(
            user_id=user.id,
            course_id=course.id,
            stage=JobStage.QUEUED,
            status=JobStatus.RUNNING,
            progress_pct=0,
        )
        db.add(job)
        db.commit()
        return factory, job.id, user.id, course.id, video.id


def test_build_video_part_enforces_gemini_59999s_limit() -> None:
    part = _build_video_part(
        "https://www.youtube.com/watch?v=0sOvCWFmrtA",
        start_seconds=59700,
        end_seconds=GEMINI_MAX_VIDEO_OFFSET_SECONDS,
    )
    assert part.video_metadata is not None
    assert part.video_metadata.end_offset == "59999s"

    with pytest.raises(LLMProviderError) as exc_info:
        _build_video_part(
            "https://www.youtube.com/watch?v=0sOvCWFmrtA",
            start_seconds=59700,
            end_seconds=60000,
        )
    assert exc_info.value.code == "llm_video_offset_exceeded"
    assert "59999s" in exc_info.value.message


def test_slice_transcript_from_start_preserves_original_timestamps() -> None:
    sliced = slice_transcript_from_start(_sample_transcript(), 36900)
    assert len(sliced.segments) == 1
    assert sliced.segments[0].start_seconds == 36900.0
    assert "pytest" in sliced.full_text


@pytest.mark.asyncio
async def test_fallback_chain_transcript_then_audio_then_honest_failure() -> None:
    tx = _sample_transcript()
    # Tier 2 succeeds (captions available)
    res_tx, mode_tx = await attempt_video_content_fallback(
        video_id="0sOvCWFmrtA",
        video_url="https://www.youtube.com/watch?v=0sOvCWFmrtA",
        primary_error_code="llm_video_offset_exceeded",
        primary_error_message="Exceeds 59999s",
        start_time_seconds=36900,
        transcript_provider=_FakeTxProvider(result=tx),
        audio_transcriber=_FakeAudioFallback(error=AssertionError("should not run")),
    )
    assert mode_tx == "transcript_fallback"
    assert len(res_tx.segments) == 1

    # Tier 2 fails (no captions) -> Tier 3 audio succeeds
    audio_tx = TranscriptData(
        segments=[TranscriptSegment(0, "Audio transcript text.", None, None)],
        full_text="Audio transcript text.",
        has_timestamps=False,
        language="en",
        source="audio_transcription",
        transcript_hash=compute_transcript_hash("Audio transcript text."),
    )
    res_a, mode_a = await attempt_video_content_fallback(
        video_id="nocaps12345",
        video_url="https://www.youtube.com/watch?v=nocaps12345",
        primary_error_code="llm_video_unsupported",
        primary_error_message="Invalid arg",
        transcript_provider=_FakeTxProvider(error=TranscriptError("No captions")),
        audio_transcriber=_FakeAudioFallback(result=audio_tx),
    )
    assert mode_a == "audio_transcription_fallback"
    assert res_a.has_timestamps is False

    # All tiers fail -> honest error listing every reason, never fabricates
    with pytest.raises(TranscriptError) as exc_info:
        await attempt_video_content_fallback(
            video_id="nocaps12345",
            video_url="https://www.youtube.com/watch?v=nocaps12345",
            primary_error_code="llm_video_unsupported",
            primary_error_message="Invalid arg",
            transcript_provider=_FakeTxProvider(error=TranscriptError("No captions")),
            audio_transcriber=_FakeAudioFallback(error=TranscriptError("ffmpeg missing")),
        )
    msg = exc_info.value.message
    assert "llm_video_unsupported" in msg
    assert "No captions" in msg
    assert "ffmpeg missing" in msg


@pytest.mark.asyncio
async def test_video_mode_uses_transcript_fallback_on_overlong_video(tmp_path: Path) -> None:
    factory, job_id, user_id, course_id, video_id = _seed_job(
        tmp_path, duration_seconds=68427, start_seconds=36900
    )
    llm = _StubLLM()
    results = await run_gemini_video_course(
        factory=factory,
        job_id=job_id,
        user_id=user_id,
        course_id=course_id,
        video_ids=[video_id],
        initial_checkpoint={},
        daily_target_minutes=45,
        study_weekdays=None,
        llm=llm,
        start_time_seconds=36900,
        transcript_provider=_FakeTxProvider(result=_sample_transcript()),
    )
    # Skipped wasting 20 Gemini video calls!
    assert llm.video_calls == 0
    assert llm.text_struct_calls >= 1
    assert len(results) == 1
    assert results[0][1].analysis_mode == "transcript_fallback"


@pytest.mark.asyncio
async def test_video_mode_fails_honestly_when_inaccessible_or_no_fallback(tmp_path: Path) -> None:
    factory, job_id, user_id, course_id, video_id = _seed_job(
        tmp_path, duration_seconds=600, start_seconds=0
    )
    # Private/inaccessible video must NOT trigger fallback scraping.
    inaccessible_llm = _StubLLM(fail_video_code="llm_video_inaccessible")
    with pytest.raises(LLMProviderError) as exc_info:
        await run_gemini_video_course(
            factory=factory,
            job_id=job_id,
            user_id=user_id,
            course_id=course_id,
            video_ids=[video_id],
            initial_checkpoint={},
            daily_target_minutes=45,
            study_weekdays=None,
            llm=inaccessible_llm,
            transcript_provider=_FakeTxProvider(error=AssertionError("must not call fallback")),
        )
    assert exc_info.value.code == "llm_video_inaccessible"

    # Unsupported video with disabled/unavailable fallbacks fails transparently.
    unsupported_llm = _StubLLM(fail_video_code="llm_video_unsupported")
    with pytest.raises(LLMProviderError) as exc_info2:
        await run_gemini_video_course(
            factory=factory,
            job_id=job_id,
            user_id=user_id,
            course_id=course_id,
            video_ids=[video_id],
            initial_checkpoint={},
            daily_target_minutes=45,
            study_weekdays=None,
            llm=unsupported_llm,
            transcript_provider=_FakeTxProvider(error=TranscriptError("Captions disabled")),
            audio_transcriber=_FakeAudioFallback(error=TranscriptError("yt-dlp missing")),
        )
    assert exc_info2.value.code == "llm_video_unsupported"
    assert "Captions disabled" in exc_info2.value.message
    assert "yt-dlp missing" in exc_info2.value.message


def _seed_valid_byok(
    factory: sessionmaker[Session],
    settings: Settings,
    user_id: UUID,
) -> None:
    """Seed valid encrypted YouTube + Gemini + Groq BYOK credentials for test user."""
    with factory() as db:
        service = BYOKService(db, settings=settings)
        yt = service.upsert_credential(
            user_id,
            provider="youtube",
            credential_type=CredentialType.YOUTUBE,
            api_key="yt-test-key-fallback-1234567890",
        )
        yt.validation_status = ValidationStatus.VALID

        gemini = service.upsert_credential(
            user_id,
            provider="gemini",
            credential_type=CredentialType.LLM,
            api_key="gm-test-key-fallback-1234567890",
        )
        gemini.validation_status = ValidationStatus.VALID

        groq = service.upsert_credential(
            user_id,
            provider="groq",
            credential_type=CredentialType.LLM,
            api_key="gq-test-key-fallback-1234567890",
        )
        groq.validation_status = ValidationStatus.VALID

        service.update_ai_config(
            user_id,
            primary_provider_id=gemini.id,
            backup_provider_id=groq.id,
            primary_model="gemini-3.5-flash-lite",
            backup_model="llama-3.3-70b-versatile",
            fallback_enabled=True,
        )
        db.commit()


def test_api_rejects_invalid_private_and_deleted_youtube_urls(tmp_path: Path) -> None:
    settings = Settings(
        environment="test",
        database_url=f"sqlite:///{(tmp_path / 'api_url.db').as_posix()}",
        jwt_secret="api-url-test-secret-32-chars-min!!",
        youtube_api_key="yt-test-key",
        byok_encryption_key=generate_encryption_key(),
        byok_enforce_setup=True,
        platform_api_keys_enabled=False,
        rate_limit_default="500/minute",
        rate_limit_auth="100/minute",
    )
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
        signup = client.post(
            "/api/v1/auth/signup",
            json={
                "email": f"url-{uuid4().hex[:6]}@example.com",
                "password": "StrongPassword123!",
                "display_name": "URL Tester",
                "timezone": "UTC",
            },
        )
        assert signup.status_code == 201
        hdr = {"Authorization": f"Bearer {signup.json()['access_token']}"}
        _seed_valid_byok(factory, settings, UUID(signup.json()["user"]["id"]))

        bad = client.post(
            "/api/v1/courses",
            json={"source_url": "https://example.com/not-youtube"},
            headers=hdr,
        )
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "invalid_youtube_url"

        with patch(
            "app.services.youtube.client.YouTubeClient.get_video",
            new=AsyncMock(side_effect=PrivateVideoError("Video is private.")),
        ):
            priv = client.post(
                "/api/v1/courses",
                json={"source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
                headers=hdr,
            )
            assert priv.status_code == 403
            assert priv.json()["error"]["code"] == "youtube_video_private"

        with patch(
            "app.services.youtube.client.YouTubeClient.get_video",
            new=AsyncMock(side_effect=DeletedVideoError("Video deleted.")),
        ):
            deleted = client.post(
                "/api/v1/courses",
                json={"source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
                headers=hdr,
            )
            assert deleted.status_code == 404
            assert deleted.json()["error"]["code"] == "youtube_video_deleted"

    app.dependency_overrides.clear()
    engine.dispose()
