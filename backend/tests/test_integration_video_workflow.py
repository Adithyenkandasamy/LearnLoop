"""Integration tests for transcript-free automatic YouTube video & playlist workflows.

Uses a clearly labeled test-only `FakeVideoLLM` double to avoid burning live Gemini quota
while exercising real FastAPI routes, DB constraints, worker checkpoint/resume,
prerequisite UUID mapping, deterministic scheduling, and note-grounded assistant context.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Generator
from pathlib import Path
from typing import TypeVar
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import app.models  # noqa: F401
import pytest
from app.core.config import Settings, get_settings
from app.core.db import Base, create_db_engine, get_db, get_sessionmaker
from app.core.rate_limit import limiter
from app.main import create_app
from app.models.enums import CourseStatus, JobStatus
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
from app.services.youtube.client import PlaylistItemMetadata, PlaylistMetadata, VideoMetadata
from app.workers.job_worker import run_job
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session, sessionmaker

T = TypeVar("T", bound=BaseModel)


class FakeVideoLLM(LLMProvider):
    """Test-only Gemini-shaped double tracking video calls and supporting fault injection."""

    def __init__(self, *, fail_on_video_url: str | None = None) -> None:
        self.fail_on_video_url = fail_on_video_url
        self.video_calls: list[str] = []

    @property
    def model_name(self) -> str:
        return "fake-gemini-video"

    async def generate_structured(
        self,
        schema: type[T],
        prompt: str,
        system: str | None = None,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResult[T]:
        usage = TokenUsage(input_tokens=10, output_tokens=20)
        if schema is ReconciledOutline:
            val: BaseModel = ReconciledOutline(
                course_summary="Video course summary.",
                topics=[
                    RawTopic(
                        title="Core Concepts",
                        summary="Foundational ideas.",
                        start_seconds=0.0,
                        end_seconds=300.0,
                        subtopics=[
                            RawSubtopic(title="Intro", start_seconds=0.0, end_seconds=150.0),
                            RawSubtopic(title="Intuition", start_seconds=150.0, end_seconds=300.0),
                        ],
                    ),
                    RawTopic(
                        title="Applied Example",
                        summary="Worked example building on core concepts.",
                        start_seconds=300.0,
                        end_seconds=600.0,
                        prerequisites=["Core Concepts"],
                        subtopics=[
                            RawSubtopic(title="Setup", start_seconds=300.0, end_seconds=450.0),
                            RawSubtopic(
                                title="Walkthrough", start_seconds=450.0, end_seconds=600.0
                            ),
                        ],
                    ),
                ],
            )
        elif schema is LessonNote:
            val = LessonNote(
                title="Video Lesson Notes",
                summary="Key definitions and worked example.",
                key_points=["Start with definitions", "Verify every step"],
                key_terms=[
                    NoteKeyTerm(
                        term="Gradient",
                        definition="Direction of steepest ascent.",
                        timestamp_seconds=150.0,
                    )
                ],
                recap="Review the worked example.",
            )
        elif schema is QuizDraft:
            val = QuizDraft(
                questions=[
                    QuizQuestionCandidate(
                        question="What does the gradient point toward?",
                        options=["Steepest ascent", "Zero loss always"],
                        correct_index=0,
                        explanation="The gradient points in the direction of steepest ascent.",
                        evidence_quote="direction of steepest ascent",
                        evidence_timestamp=150.0,
                    )
                ]
            )
        else:
            raise AssertionError(f"Unexpected schema: {schema}")
        return LLMResult(
            value=schema.model_validate(val.model_dump()),
            model=self.model_name,
            usage=usage,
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
        self.video_calls.append(video_url)
        if self.fail_on_video_url and video_url == self.fail_on_video_url:
            raise LLMProviderError("Transient high demand (HTTP 503)")
        if schema is ChunkOutline:
            val: BaseModel = ChunkOutline(
                chunk_index=0,
                topics=[
                    RawTopic(
                        title="Core Concepts",
                        summary="Foundational ideas.",
                        start_seconds=0.0,
                        end_seconds=300.0,
                        subtopics=[
                            RawSubtopic(title="Intro", start_seconds=0.0, end_seconds=150.0),
                            RawSubtopic(title="Intuition", start_seconds=150.0, end_seconds=300.0),
                        ],
                    ),
                    RawTopic(
                        title="Applied Example",
                        summary="Worked example building on core concepts.",
                        start_seconds=300.0,
                        end_seconds=600.0,
                        prerequisites=["Core Concepts"],
                        subtopics=[
                            RawSubtopic(title="Setup", start_seconds=300.0, end_seconds=450.0),
                            RawSubtopic(
                                title="Walkthrough", start_seconds=450.0, end_seconds=600.0
                            ),
                        ],
                    ),
                ],
            )
            return LLMResult(
                value=schema.model_validate(val.model_dump()),
                model=self.model_name,
                usage=TokenUsage(input_tokens=100, output_tokens=40),
            )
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
        yield "From the lecture notes: gradient points toward steepest ascent."


@pytest.fixture()
def video_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Settings]]:
    pg_url = os.environ.get("LEARNLOOP_TEST_POSTGRES_URL")
    db_url = pg_url if pg_url else f"sqlite:///{(tmp_path / 'video_flow.db').as_posix()}"
    settings = Settings(
        environment="test",
        database_url=db_url,
        jwt_secret="video-integration-secret-32-chars-min!",
        frontend_origin="http://localhost:5173",
        llm_provider="gemini",
        gemini_api_key=None,
        gemini_model="gemini-3.5-flash-lite",
        anthropic_api_key=None,
        youtube_api_key=None,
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


def _signup_hdr(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/signup",
        json={
            "email": f"vid-{uuid4().hex[:8]}@example.com",
            "password": "StrongPassword123!",
            "display_name": "Video Learner",
            "timezone": "UTC",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_single_video_auto_course_no_transcript(
    video_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, settings = video_env
    hdr = _signup_hdr(client)
    meta = VideoMetadata(
        video_id="aircAruvnKk",
        title="Neural Networks Chapter 1",
        description="Deep learning intro.",
        channel_title="3Blue1Brown",
        duration_seconds=600,
    )
    with patch("app.api.routers.courses.YouTubeClient.get_video", new=AsyncMock(return_value=meta)):
        created = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "daily_target_minutes": 30,
                "study_weekdays": [0, 2, 4],
            },
            headers=hdr,
        )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["deduplicated"] is False
    assert body["job"] is not None
    assert body["job"]["status"] == "queued"
    course_id = body["course"]["id"]
    job_id = UUID(body["job"]["id"])

    # Missing GEMINI_API_KEY fails honestly (never fabricates from metadata).
    with patch("app.workers.video_mode.get_settings", return_value=settings):
        failed = asyncio.run(run_job(job_id, session_factory=factory))
    assert failed is not None
    assert failed.status == JobStatus.FAILED
    assert failed.error_code == "llm_api_key_missing"

    # Claude without transcript fails honestly with llm_video_provider_required.
    claude_settings = settings.model_copy(
        update={"llm_provider": "claude", "anthropic_api_key": "sk-test"}
    )
    client.post(f"/api/v1/jobs/{job_id}/retry?run_worker=false", headers=hdr)
    with patch("app.workers.video_mode.get_settings", return_value=claude_settings):
        failed_claude = asyncio.run(run_job(job_id, session_factory=factory))
    assert failed_claude is not None
    assert failed_claude.status == JobStatus.FAILED
    assert failed_claude.error_code == "llm_video_provider_required"

    # Retry with Gemini-shaped test double -> full course built with zero transcript.
    client.post(f"/api/v1/jobs/{job_id}/retry?run_worker=false", headers=hdr)
    fake_llm = FakeVideoLLM()
    done = asyncio.run(run_job(job_id, session_factory=factory, llm_factory=lambda: fake_llm))
    assert done is not None
    assert done.status == JobStatus.COMPLETED
    assert len(fake_llm.video_calls) >= 1

    detail = client.get(f"/api/v1/courses/{course_id}", headers=hdr).json()
    assert detail["status"] == CourseStatus.READY.value
    assert len(detail["topics"]) == 2
    t1_id = detail["topics"][0]["id"]
    t2_prereqs = detail["topics"][1]["prerequisite_topic_ids"]
    # Prerequisite mapped to real DB UUID (not pipeline-local string).
    assert t2_prereqs == [t1_id]

    sched = client.get(f"/api/v1/courses/{course_id}/schedule", headers=hdr).json()
    assert sched["target_daily_minutes"] == 30
    assert sched["total_days"] >= 1

    # Cleanup on shared Postgres.
    assert client.delete("/api/v1/profile", headers=hdr).status_code == 200


def test_playlist_individual_video_processing_and_resume(
    video_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, _settings = video_env
    hdr = _signup_hdr(client)
    p_meta = PlaylistMetadata(
        playlist_id="PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi",
        title="Neural Networks Playlist",
        description="2-video playlist.",
        channel_title="3Blue1Brown",
        published_at="2017-10-16T00:00:00Z",
        items=[
            PlaylistItemMetadata(video_id="aircAruvnKk", title="Chapter 1", position=0),
            PlaylistItemMetadata(video_id="IHZwWFHWa-w", title="Chapter 2", position=1),
        ],
    )
    with patch(
        "app.api.routers.courses.YouTubeClient.get_playlist",
        new=AsyncMock(return_value=p_meta),
    ):
        created = client.post(
            "/api/v1/courses",
            json={
                "source_url": "https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi",
                "daily_target_minutes": 45,
            },
            headers=hdr,
        )
    assert created.status_code == 201
    course_id = created.json()["course"]["id"]
    job_id = UUID(created.json()["job"]["id"])

    # Fail on video 2: video 1 checkpoint MUST be saved.
    failing_llm = FakeVideoLLM(fail_on_video_url="https://www.youtube.com/watch?v=IHZwWFHWa-w")
    failed = asyncio.run(run_job(job_id, session_factory=factory, llm_factory=lambda: failing_llm))
    assert failed is not None
    assert failed.status == JobStatus.FAILED
    assert failed.checkpoint_data["playlist_completed_count"] == 1
    assert failed.checkpoint_data["playlist_total_count"] == 2

    # Verify public job endpoint exposes playlist checkpoint summary counters.
    job_view = client.get(f"/api/v1/jobs/{job_id}", headers=hdr).json()
    assert job_view["checkpoint"]["playlist_completed_count"] == 1
    assert job_view["checkpoint"]["playlist_total_count"] == 2

    # Retry: video 1 MUST be skipped (resume from checkpoint), only video 2 called!
    client.post(f"/api/v1/jobs/{job_id}/retry?run_worker=false", headers=hdr)
    resumed_llm = FakeVideoLLM()
    done = asyncio.run(run_job(job_id, session_factory=factory, llm_factory=lambda: resumed_llm))
    assert done is not None
    assert done.status == JobStatus.COMPLETED
    assert all("aircAruvnKk" not in url for url in resumed_llm.video_calls)
    assert any("IHZwWFHWa-w" in url for url in resumed_llm.video_calls)

    detail = client.get(f"/api/v1/courses/{course_id}", headers=hdr).json()
    assert detail["status"] == CourseStatus.READY.value
    assert len(detail["topics"]) == 4  # 2 topics per video

    sched = client.get(f"/api/v1/courses/{course_id}/schedule", headers=hdr).json()
    assert sched["total_days"] >= 1
    assert client.delete("/api/v1/profile", headers=hdr).status_code == 200


def test_create_course_run_worker_atomic_claim_and_timeout(
    video_env: tuple[TestClient, sessionmaker[Session], Settings],
) -> None:
    client, factory, _settings = video_env
    hdr = _signup_hdr(client)
    meta = VideoMetadata(
        video_id="aircAruvnKk",
        title="Neural Networks Chapter 1",
        description="Deep learning intro.",
        channel_title="3Blue1Brown",
        duration_seconds=600,
    )
    mock_run_job = AsyncMock(return_value=None)
    with (
        patch("app.api.routers.courses.YouTubeClient.get_video", new=AsyncMock(return_value=meta)),
        patch("app.api.routers.courses.run_job", new=mock_run_job),
    ):
        created = client.post(
            "/api/v1/courses?run_worker=true",
            json={
                "source_url": "https://www.youtube.com/watch?v=aircAruvnKk",
                "daily_target_minutes": 30,
            },
            headers=hdr,
        )
    assert created.status_code == 201, created.text
    job_id = UUID(created.json()["job"]["id"])
    mock_run_job.assert_awaited_once_with(job_id)

    # Atomic claim: a job already RUNNING must NOT be claimed twice.
    from app.models.schedule import ProcessingJob
    from sqlalchemy import select

    with factory() as db:
        row = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id))
        assert row is not None
        row.status = JobStatus.RUNNING
        row.attempts = 1
        db.commit()

    skipped = asyncio.run(run_job(job_id, session_factory=factory, llm_factory=FakeVideoLLM))
    assert skipped is not None
    assert skipped.status == JobStatus.RUNNING
    assert skipped.attempts == 1

    # Reset to QUEUED and verify TimeoutError transitions honestly to FAILED with llm_timeout.
    with factory() as db:
        row = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id))
        assert row is not None
        row.status = JobStatus.QUEUED
        db.commit()

    with patch(
        "app.workers.job_worker.run_gemini_video_course",
        new=AsyncMock(side_effect=TimeoutError("Gemini hung")),
    ):
        timed_out = asyncio.run(
            run_job(job_id, session_factory=factory, llm_factory=FakeVideoLLM)
        )
    assert timed_out is not None
    assert timed_out.status == JobStatus.FAILED
    assert timed_out.error_code == "llm_timeout"
    assert "timed out" in (timed_out.error_detail or "").lower()
    assert client.delete("/api/v1/profile", headers=hdr).status_code == 200
