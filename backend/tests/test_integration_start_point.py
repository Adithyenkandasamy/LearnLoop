"""Tests for Choose Your Starting Point (start_time_seconds) across API, Gemini runner, & DB."""

from __future__ import annotations

import asyncio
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
from app.models.enums import CourseStatus, CredentialType, JobStatus, ValidationStatus
from app.services.byok.service import BYOKService
from app.services.llm.provider import LLMProvider, LLMResult, TokenUsage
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
from app.services.pipeline.video_runner import (
    VideoAnalysisInput,
    VideoAnalysisRunner,
    _validate_video_outline,
    build_video_cache_key,
    build_video_windows,
)
from app.services.youtube.client import PlaylistItemMetadata, PlaylistMetadata, VideoMetadata
from app.workers.job_worker import run_job
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

T = TypeVar("T", bound=BaseModel)


class RecordingVideoLLM(LLMProvider):
    """Test-only Gemini double recording every video offset passed by VideoAnalysisRunner."""

    def __init__(self, outline_topics: list[RawTopic]) -> None:
        self.outline_topics = outline_topics
        self.calls: list[tuple[str, int | None, int | None]] = []

    @property
    def model_name(self) -> str:
        return "test-video-offset"

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        if schema is ReconciledOutline:
            val: BaseModel = ReconciledOutline(
                course_summary="Remaining lecture.",
                topics=self.outline_topics,
            )
        else:
            raise AssertionError(f"Unexpected non-video schema: {schema}")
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
        self.calls.append((schema.__name__, start_seconds, end_seconds))
        lo = float(start_seconds or 0)
        if schema is ChunkOutline:
            val: BaseModel = ChunkOutline(chunk_index=0, topics=self.outline_topics)
        elif schema is LessonNote:
            val = LessonNote(
                title="Remaining Lesson Notes",
                summary="Covers content from the selected start onward.",
                key_points=["Key point from remaining clip"],
                key_terms=[
                    NoteKeyTerm(
                        term="Concept",
                        definition="Explained after starting point.",
                        timestamp_seconds=lo + 30.0,
                    )
                ],
                recap="Review remaining concepts.",
            )
        elif schema is QuizDraft:
            val = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="What is explained in this remaining segment?",
                        options=["Target concept", "Skipped intro"],
                        correct_index=0,
                        explanation="Explained strictly after the start point.",
                        evidence_quote="remaining segment concept",
                        evidence_timestamp=lo + 30.0,
                    )
                ]
            )
        else:
            raise AssertionError(f"Unexpected video schema: {schema}")
        return LLMResult(
            value=schema.model_validate(val.model_dump()),
            model=self.model_name,
            usage=TokenUsage(input_tokens=20, output_tokens=20),
        )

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


@pytest.fixture()
def api_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Settings]]:
    settings = Settings(
        environment="test",
        database_url=f"sqlite:///{(tmp_path / 'start_point.db').as_posix()}",
        jwt_secret="start-point-test-secret-32-chars-min!",
        frontend_origin="http://localhost:5173",
        llm_provider="gemini",
        gemini_api_key=None,
        youtube_api_key=None,
        byok_encryption_key=generate_encryption_key(),
        byok_enforce_setup=True,
        platform_api_keys_enabled=False,
        rate_limit_default="500/minute",
        rate_limit_auth="100/minute",
        rate_limit_ai="100/minute",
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
        yield client, factory, settings

    app.dependency_overrides.clear()
    engine.dispose()


def _seed_valid_byok(
    factory: sessionmaker[Session],
    settings: Settings,
    user_id: UUID,
) -> None:
    """Seed valid encrypted YouTube + Gemini + Groq BYOK credentials for test user."""
    with factory() as db:
        service = BYOKService(db, settings=settings)
        service.upsert_credential(
            user_id,
            provider="youtube",
            credential_type=CredentialType.YOUTUBE,
            api_key="yt-test-key-start-point-12345678",
        )
        yt = service.creds.get_active_youtube(user_id)
        assert yt is not None
        yt.validation_status = ValidationStatus.VALID

        gemini = service.upsert_credential(
            user_id,
            provider="gemini",
            credential_type=CredentialType.LLM,
            api_key="gm-test-key-start-point-12345678",
        )
        gemini.validation_status = ValidationStatus.VALID

        groq = service.upsert_credential(
            user_id,
            provider="groq",
            credential_type=CredentialType.LLM,
            api_key="gq-test-key-start-point-12345678",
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


def _signup_hdr(client: TestClient) -> tuple[dict[str, str], UUID]:
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"sp-{uuid4().hex[:8]}@example.com",
            "password": "StrongPassword123!",
            "display_name": "Start Learner",
            "timezone": "UTC",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, UUID(data["user"]["id"])


@pytest.mark.parametrize(
    ("label", "start_s"),
    [
        ("00:00", 0),
        ("00:30", 1800),
        ("01:25", 5100),
        ("02:00", 7200),
    ],
)
def test_windows_and_cache_key_respect_start_points(label: str, start_s: int) -> None:
    duration = 10800  # 3 hours
    wins = build_video_windows(duration, start_time_seconds=start_s)
    assert wins[0].start_seconds == start_s, f"Failed for {label}"
    assert wins[-1].end_seconds == duration

    base_key = build_video_cache_key("abc12345678", duration, "gemini-3.5-flash-lite")
    start_key = build_video_cache_key(
        "abc12345678", duration, "gemini-3.5-flash-lite", start_time_seconds=start_s
    )
    if start_s == 0:
        assert start_key == base_key  # 100% backward compatible
    else:
        assert start_key != base_key


def test_mid_topic_start_and_relative_timestamp_shift() -> None:
    # Video 0..7200s, user starts at 00:30 (1800s) mid-way through Topic 1 (0..2400s).
    outline = ReconciledOutline(
        course_summary="Full lecture",
        topics=[
            RawTopic(title="Skipped Intro", start_seconds=0.0, end_seconds=1200.0),
            RawTopic(
                title="Mid Topic",
                start_seconds=1200.0,
                end_seconds=2400.0,
                subtopics=[
                    RawSubtopic(title="Watched sub", start_seconds=1200.0, end_seconds=1750.0),
                    RawSubtopic(title="Remaining sub", start_seconds=1750.0, end_seconds=2400.0),
                ],
            ),
            RawTopic(
                title="Next Topic",
                start_seconds=2400.0,
                end_seconds=7200.0,
                prerequisites=["Mid Topic"],
            ),
        ],
    )
    res = _validate_video_outline(outline, 7200, start_time_seconds=1800)
    assert res.is_valid
    assert [t.title for t in res.topics] == ["Mid Topic", "Next Topic"]
    assert res.topics[0].start_seconds == 1800.0
    assert res.topics[0].end_seconds == 2400.0
    assert len(res.topics[0].subtopics) == 1
    assert res.topics[0].subtopics[0].title == "Remaining sub"
    assert res.topics[0].subtopics[0].start_seconds == 1800.0
    assert res.topics[1].prerequisite_ids == ["topic-1"]

    # Defensive shift when model returns clip-relative timestamps [0..600] for a [5100..5700] clip
    rel_outline = ReconciledOutline(
        course_summary="Clip relative",
        topics=[
            RawTopic(title="Clip Part A", start_seconds=0.0, end_seconds=300.0),
            RawTopic(title="Clip Part B", start_seconds=300.0, end_seconds=600.0),
        ],
    )
    shifted = _validate_video_outline(rel_outline, 5700, start_time_seconds=5100)
    assert shifted.is_valid
    assert shifted.topics[0].start_seconds == 5100.0
    assert shifted.topics[0].end_seconds == 5400.0
    assert shifted.topics[1].start_seconds == 5400.0
    assert shifted.topics[1].end_seconds == 5700.0


def test_api_validation_workflow_and_backward_compatibility(
    api_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, settings = api_env
    hdr, user_id = _signup_hdr(client)
    _seed_valid_byok(factory, settings, user_id)
    meta = VideoMetadata(
        video_id="aircAruvnKk",
        title="Long Systems Lecture",
        description="3-hour lecture.",
        channel_title="SystemsLab",
        duration_seconds=10800,
    )

    with patch(
        "app.services.youtube.client.YouTubeClient.get_video",
        new=AsyncMock(return_value=meta),
    ):
        # Negative start_time_seconds -> 422
        neg = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "start_time_seconds": -60,
            },
            headers=hdr,
        )
        assert neg.status_code == 422

        # Exceeding / equal to video duration -> 422 invalid_start_time
        too_late = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "start_time_seconds": 10800,
            },
            headers=hdr,
        )
        assert too_late.status_code == 422
        assert too_late.json()["error"]["code"] == "invalid_start_time"

        # 01:25 (5100s) -> creates course with start_time_seconds=5100
        created = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "daily_target_minutes": 45,
                "start_time_seconds": 5100,
            },
            headers=hdr,
        )
        assert created.status_code == 201, created.text
        course_id = created.json()["course"]["id"]
        job_id = UUID(created.json()["job"]["id"])
        assert created.json()["job"]["status"] == "queued"

        # Backward compat: omitting start_time_seconds defaults to 0 and creates separate course
        legacy = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "daily_target_minutes": 45,
            },
            headers=hdr,
        )
        assert legacy.status_code == 201
        assert legacy.json()["deduplicated"] is False
        legacy_id = legacy.json()["course"]["id"]
        assert legacy_id != course_id

    # Playlist rejects non-zero start_time_seconds cleanly
    p_meta = PlaylistMetadata(
        playlist_id="PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi",
        title="Playlist",
        description="",
        channel_title="3Blue1Brown",
        items=[PlaylistItemMetadata(video_id="aircAruvnKk", title="Ch 1", position=0)],
    )
    with patch(
        "app.services.youtube.client.YouTubeClient.get_playlist",
        new=AsyncMock(return_value=p_meta),
    ):
        pl_bad = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi",
                "start_time_seconds": 600,
            },
            headers=hdr,
        )
        assert pl_bad.status_code == 422
        assert pl_bad.json()["error"]["code"] == "invalid_start_time"

    # Run job for 01:25 (5100s) course -> verify Gemini ONLY sees >= 5100s and schedule = 5700s
    llm = RecordingVideoLLM(
        outline_topics=[
            RawTopic(title="Already Watched", start_seconds=0.0, end_seconds=5100.0),
            RawTopic(title="Remaining Part 1", start_seconds=5100.0, end_seconds=7800.0),
            RawTopic(
                title="Remaining Part 2",
                start_seconds=7800.0,
                end_seconds=10800.0,
                prerequisites=["Remaining Part 1"],
            ),
        ]
    )
    done = asyncio.run(run_job(job_id, session_factory=factory, llm_factory=lambda: llm))
    assert done is not None
    assert done.status == JobStatus.COMPLETED
    assert len(llm.calls) >= 1
    assert all(start is not None and start >= 5100 for _s, start, _e in llm.calls)

    detail = client.get(f"/api/v1/courses/{course_id}", headers=hdr).json()
    assert detail["status"] == CourseStatus.READY.value
    assert detail["start_time_seconds"] == 5100
    assert [t["title"] for t in detail["topics"]] == ["Remaining Part 1", "Remaining Part 2"]
    assert detail["topics"][0]["lessons"][0]["start_seconds"] == 5100.0
    assert detail["topics"][1]["lessons"][0]["end_seconds"] == 10800.0

    # Schedule duration MUST equal remaining duration (10800 - 5100 = 5700s), not 10800s!
    sched = client.get(f"/api/v1/courses/{course_id}/schedule", headers=hdr).json()
    assert sched["total_duration_seconds"] == 5700.0

    # Backward compat: legacy course created without start_time_seconds reports 0
    legacy_detail = client.get(f"/api/v1/courses/{legacy_id}", headers=hdr).json()
    assert legacy_detail["start_time_seconds"] == 0

    # Verify runner rejects start_time_seconds >= duration_seconds directly
    with pytest.raises(ValueError, match="start_time_seconds"):
        asyncio.run(
            VideoAnalysisRunner(llm).run(
                VideoAnalysisInput(
                    video_id="aircAruvnKk",
                    video_url="https://www.youtube.com/watch?v=aircAruvnKk",
                    title="Too Late",
                    duration_seconds=600,
                    start_time_seconds=600,
                )
            )
        )
