"""Tests for Google Gemini provider (`google-genai` SDK) and registry switching."""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from app.services.llm import (
    DEFAULT_CLAUDE_MODEL,
    DEFAULT_GEMINI_MODEL,
    ClaudeLLMProvider,
    GeminiLLMProvider,
    LLMError,
    LLMOutputParseError,
    LLMProviderError,
    MissingApiKeyError,
    create_llm_provider_from_settings,
    get_llm_provider,
    list_providers,
)
from app.services.pipeline import (
    ChunkOutline,
    LessonNote,
    PipelineRunner,
    ReconciledOutline,
)
from app.services.pipeline.types import QuizDraft
from app.services.transcripts import TranscriptData, TranscriptSegment, compute_transcript_hash
from google.genai import errors as genai_errors
from google.genai import models as genai_models
from google.genai import types as genai_types
from pydantic import BaseModel


class _SampleSchema(BaseModel):
    topic: str
    subtopics: list[str]
    start_seconds: float | None = None


def _fake_response(
    text: str | None,
    *,
    finish_reason: str = "STOP",
    block_reason: str | None = None,
    model_version: str = "gemini-2.5-flash",
    prompt_tokens: int = 120,
    candidates_tokens: int = 40,
    thoughts_tokens: int = 10,
    cached_tokens: int = 5,
) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        model_version=model_version,
        candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name=finish_reason))],
        prompt_feedback=SimpleNamespace(
            block_reason=SimpleNamespace(name=block_reason) if block_reason else None
        ),
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=candidates_tokens,
            thoughts_token_count=thoughts_tokens,
            cached_content_token_count=cached_tokens,
        ),
    )


def _fake_client(
    *,
    generate_fn: Any = None,
    stream_fn: Any = None,
) -> SimpleNamespace:
    async def _default_gen(**_kwargs: Any) -> SimpleNamespace:
        return _fake_response("{}")

    async def _default_stream(**_kwargs: Any) -> AsyncIterator[SimpleNamespace]:
        async def _iter() -> AsyncIterator[SimpleNamespace]:
            yield _fake_response("hi ")
            yield _fake_response("there")

        return _iter()

    return SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                generate_content=generate_fn or _default_gen,
                generate_content_stream=stream_fn or _default_stream,
            )
        )
    )


def test_registry_and_settings_provider_switching() -> None:
    assert "gemini" in list_providers()
    assert "claude" in list_providers()
    assert isinstance(get_llm_provider("gemini", api_key="k"), GeminiLLMProvider)
    assert isinstance(get_llm_provider("claude", api_key="k"), ClaudeLLMProvider)

    settings = SimpleNamespace(
        platform_api_keys_enabled=True,
        llm_provider="gemini",
        gemini_api_key="g-key",
        gemini_model="gemini-3.5-flash-lite",
        anthropic_api_key="a-key",
        anthropic_model=DEFAULT_CLAUDE_MODEL,
    )
    gem = create_llm_provider_from_settings(settings)
    assert isinstance(gem, GeminiLLMProvider)
    assert gem.model_name == "gemini-3.5-flash-lite"

    cla = create_llm_provider_from_settings(settings, provider_override="claude")
    assert isinstance(cla, ClaudeLLMProvider)
    assert cla.model_name == DEFAULT_CLAUDE_MODEL

    with pytest.raises(ValueError, match="Unknown LLM provider"):
        create_llm_provider_from_settings(settings, provider_override="invalid")

    disabled_settings = SimpleNamespace(
        platform_api_keys_enabled=False,
        llm_provider="gemini",
        gemini_api_key="g-key",
        gemini_model="gemini-3.5-flash-lite",
        anthropic_api_key="a-key",
        anthropic_model=DEFAULT_CLAUDE_MODEL,
    )
    with pytest.raises(LLMError) as exc_info:
        create_llm_provider_from_settings(disabled_settings)
    assert exc_info.value.code == "byok_llm_required"
    assert exc_info.value.http_status == 403


@pytest.mark.asyncio
async def test_gemini_missing_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    provider = GeminiLLMProvider(api_key="")
    assert provider.model_name == DEFAULT_GEMINI_MODEL
    with pytest.raises(MissingApiKeyError):
        await provider.generate_text("hello")
    with pytest.raises(MissingApiKeyError):
        await provider.generate_structured(_SampleSchema, "hello")
    with pytest.raises(MissingApiKeyError):
        _ = [chunk async for chunk in provider.stream_text("hello")]


@pytest.mark.asyncio
async def test_gemini_sdk_signatures_structured_text_stream_and_usage() -> None:
    gen_params = set(inspect.signature(genai_models.AsyncModels.generate_content).parameters)
    stream_params = set(
        inspect.signature(genai_models.AsyncModels.generate_content_stream).parameters
    )
    seen_configs: list[genai_types.GenerateContentConfig] = []

    async def gen_fn(**kwargs: Any) -> SimpleNamespace:
        assert set(kwargs.keys()) <= gen_params
        cfg = kwargs["config"]
        assert isinstance(cfg, genai_types.GenerateContentConfig)
        seen_configs.append(cfg)
        if cfg.response_mime_type == "application/json":
            return _fake_response('{"topic": "Vectors", "subtopics": ["Dot product"]}')
        return _fake_response("Linear algebra studies vector spaces.")

    async def stream_fn(**kwargs: Any) -> AsyncIterator[SimpleNamespace]:
        assert set(kwargs.keys()) <= stream_params

        async def _iter() -> AsyncIterator[SimpleNamespace]:
            yield _fake_response("Part 1 ")
            yield _fake_response("Part 2")

        return _iter()

    provider = GeminiLLMProvider(
        api_key="test-secret",
        client=_fake_client(generate_fn=gen_fn, stream_fn=stream_fn),
    )

    sres = await provider.generate_structured(_SampleSchema, "Extract", system="sys")
    assert sres.value.topic == "Vectors"
    assert sres.value.subtopics == ["Dot product"]
    assert sres.value.start_seconds is None
    assert sres.usage.input_tokens == 120
    assert sres.usage.output_tokens == 50  # 40 candidates + 10 thoughts
    assert sres.usage.cache_read_tokens == 5
    assert sres.stop_reason == "STOP"
    assert seen_configs[0].response_json_schema == _SampleSchema.model_json_schema()

    tres = await provider.generate_text("Explain", system="sys")
    assert tres.value == "Linear algebra studies vector spaces."

    chunks = [c async for c in provider.stream_text("Stream", system="sys")]
    assert "".join(chunks) == "Part 1 Part 2"


@pytest.mark.asyncio
async def test_gemini_invalid_json_and_safety_blocks_raise_parse_error() -> None:
    bad_json_provider = GeminiLLMProvider(
        api_key="k",
        client=_fake_client(generate_fn=lambda **_kw: _async_val(_fake_response("not json"))),
    )
    with pytest.raises(LLMOutputParseError):
        await bad_json_provider.generate_structured(_SampleSchema, "prompt")

    safety_provider = GeminiLLMProvider(
        api_key="k",
        client=_fake_client(
            generate_fn=lambda **_kw: _async_val(_fake_response("", finish_reason="SAFETY"))
        ),
    )
    with pytest.raises(LLMOutputParseError, match="SAFETY"):
        await safety_provider.generate_structured(_SampleSchema, "prompt")

    prompt_block_provider = GeminiLLMProvider(
        api_key="k",
        client=_fake_client(
            generate_fn=lambda **_kw: _async_val(_fake_response(None, block_reason="SAFETY"))
        ),
    )
    with pytest.raises(LLMOutputParseError, match="blocked prompt"):
        await prompt_block_provider.generate_text("prompt")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "status", "expected_code", "expected_http"),
    [
        (401, "UNAUTHENTICATED", "llm_auth_failed", 502),
        (403, "PERMISSION_DENIED", "llm_auth_failed", 502),
        (429, "RESOURCE_EXHAUSTED", "llm_rate_limited", 429),
        (404, "NOT_FOUND", "llm_model_not_found", 502),
        (504, "DEADLINE_EXCEEDED", "llm_timeout", 504),
    ],
)
async def test_gemini_error_mapping_and_secret_redaction(
    code: int,
    status: str,
    expected_code: str,
    expected_http: int,
) -> None:
    secret = "AIzaFAKE_SECRET_SHOULD_BE_REDACTED_123"

    async def fail_fn(**_kwargs: Any) -> SimpleNamespace:
        raise genai_errors.APIError(
            code,
            {"error": {"code": code, "status": status, "message": f"bad key {secret}"}},
        )

    provider = GeminiLLMProvider(api_key=secret, client=_fake_client(generate_fn=fail_fn))
    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate_text("hi")
    assert exc_info.value.code == expected_code
    assert exc_info.value.http_status == expected_http
    assert secret not in str(exc_info.value)


@pytest.mark.asyncio
async def test_gemini_timeout_and_network_errors() -> None:
    async def timeout_fn(**_kwargs: Any) -> SimpleNamespace:
        raise httpx.ReadTimeout("timed out")

    provider = GeminiLLMProvider(api_key="k", client=_fake_client(generate_fn=timeout_fn))
    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate_text("hi")
    assert exc_info.value.code == "llm_timeout"
    assert exc_info.value.http_status == 504

    async def net_fn(**_kwargs: Any) -> SimpleNamespace:
        raise httpx.ConnectError("connection refused")

    provider2 = GeminiLLMProvider(api_key="k", client=_fake_client(generate_fn=net_fn))
    with pytest.raises(LLMProviderError) as exc_info2:
        await provider2.generate_text("hi")
    assert exc_info2.value.code == "llm_connection_error"
    assert exc_info2.value.http_status == 503


@pytest.mark.asyncio
async def test_pipeline_runner_works_with_gemini_provider() -> None:
    segs = [
        TranscriptSegment(0, "Vectors represent magnitude and direction.", 0.0, 20.0),
        TranscriptSegment(1, "The dot product measures alignment between vectors.", 20.0, 45.0),
    ]
    full_text = " ".join(s.text for s in segs)
    tx = TranscriptData(
        segments=segs,
        full_text=full_text,
        has_timestamps=True,
        language="en",
        source="srt",
        transcript_hash=compute_transcript_hash(full_text),
        duration_seconds=45.0,
    )

    outline_json = ChunkOutline(
        chunk_index=0,
        topics=[
            {
                "title": "Vectors & Dot Product",
                "summary": "Core vector ideas",
                "start_seconds": 0.0,
                "end_seconds": 45.0,
            }
        ],
    ).model_dump_json()
    reconciled_json = ReconciledOutline(
        course_summary="Intro to vectors",
        topics=[
            {
                "title": "Vectors & Dot Product",
                "summary": "Core vector ideas",
                "start_seconds": 0.0,
                "end_seconds": 45.0,
            }
        ],
    ).model_dump_json()
    note_json = LessonNote(
        title="Vectors",
        summary="Vectors and alignment.",
        key_points=["Dot product measures alignment."],
    ).model_dump_json()
    quiz_json = QuizDraft(
        questions=[
            {
                "question": "What does the dot product measure?",
                "options": ["Alignment between vectors", "Matrix rank"],
                "correct_index": 0,
                "explanation": "Explicitly stated at 20s.",
                "evidence_quote": "The dot product measures alignment between vectors",
                "evidence_timestamp": 20.0,
            }
        ]
    ).model_dump_json()
    replies = iter([outline_json, reconciled_json, note_json, quiz_json])

    async def gen_fn(**_kwargs: Any) -> SimpleNamespace:
        return _fake_response(next(replies))

    provider = GeminiLLMProvider(api_key="k", client=_fake_client(generate_fn=gen_fn))
    result = await PipelineRunner(provider).run(
        "vid1", "Linear Algebra", tx, video_duration_seconds=45.0
    )
    assert "completed" in result.stages_completed
    assert result.validation.is_valid is True
    assert result.quizzes[0].questions[0].verified is True
    assert result.input_tokens == 480


async def _async_val(val: Any) -> Any:
    return val


@pytest.mark.asyncio
async def test_gemini_generate_structured_from_video_part_and_metadata() -> None:
    seen_contents: list[Any] = []

    async def gen_fn(**kwargs: Any) -> SimpleNamespace:
        seen_contents.append(kwargs["contents"])
        return _fake_response(
            '{"topic": "Gradient Descent", "subtopics": ["Step size"], "start_seconds": 12.0}'
        )

    provider = GeminiLLMProvider(api_key="k", client=_fake_client(generate_fn=gen_fn))
    res = await provider.generate_structured_from_video(
        _SampleSchema,
        "https://www.youtube.com/watch?v=aircAruvnKk",
        "Summarize segment.",
        system="sys",
        start_seconds=0,
        end_seconds=120,
        fps=0.5,
    )
    assert res.value.topic == "Gradient Descent"
    assert res.value.start_seconds == 12.0

    parts = seen_contents[0]
    assert isinstance(parts, list) and len(parts) == 2
    video_part = parts[0]
    assert isinstance(video_part, genai_types.Part)
    assert video_part.file_data is not None
    assert video_part.file_data.file_uri == "https://www.youtube.com/watch?v=aircAruvnKk"
    assert video_part.video_metadata is not None
    assert video_part.video_metadata.start_offset == "0s"
    assert video_part.video_metadata.end_offset == "120s"
    assert video_part.video_metadata.fps == 0.5


@pytest.mark.asyncio
async def test_gemini_transient_retry_503_and_429_recovers_and_exhausts() -> None:
    sleeps: list[float] = []
    attempts = 0

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    async def flaky_fn(**_kwargs: Any) -> SimpleNamespace:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise genai_errors.APIError(
                503, {"error": {"code": 503, "status": "UNAVAILABLE", "message": "high demand"}}
            )
        if attempts == 2:
            raise genai_errors.APIError(
                429,
                {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "rate limit"}},
            )
        return _fake_response('{"topic": "Recovered", "subtopics": []}')

    provider = GeminiLLMProvider(
        api_key="k",
        max_transient_retries=3,
        retry_base_delay=0.5,
        sleep_fn=fake_sleep,
        client=_fake_client(generate_fn=flaky_fn),
    )
    res = await provider.generate_structured_from_video(
        _SampleSchema,
        "https://www.youtube.com/watch?v=aircAruvnKk",
        "Analyze",
    )
    assert res.value.topic == "Recovered"
    assert attempts == 3
    assert len(sleeps) == 2

    # Exhausted 503 raises llm_high_demand cleanly.
    async def always_503(**_kwargs: Any) -> SimpleNamespace:
        raise genai_errors.APIError(
            503, {"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}}
        )

    exhausted = GeminiLLMProvider(
        api_key="k",
        max_transient_retries=1,
        retry_base_delay=0.1,
        sleep_fn=fake_sleep,
        client=_fake_client(generate_fn=always_503),
    )
    with pytest.raises(LLMProviderError) as exc_info:
        await exhausted.generate_structured_from_video(
            _SampleSchema,
            "https://www.youtube.com/watch?v=aircAruvnKk",
            "Analyze",
        )
    assert exc_info.value.code == "llm_high_demand"
    assert exc_info.value.http_status == 503


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "status", "msg", "expected_code", "expected_http"),
    [
        (400, "INVALID_ARGUMENT", "unsupported video format", "llm_video_unsupported", 422),
        (403, "PERMISSION_DENIED", "video is private", "llm_video_inaccessible", 403),
        (404, "NOT_FOUND", "video not found", "llm_video_inaccessible", 404),
    ],
)
async def test_gemini_video_specific_error_codes_and_redaction(
    code: int,
    status: str,
    msg: str,
    expected_code: str,
    expected_http: int,
) -> None:
    secret = "AIzaSECRET_VIDEO_KEY_999"

    async def fail_fn(**_kwargs: Any) -> SimpleNamespace:
        raise genai_errors.APIError(
            code, {"error": {"code": code, "status": status, "message": f"{msg} {secret}"}}
        )

    provider = GeminiLLMProvider(
        api_key=secret,
        max_transient_retries=0,
        client=_fake_client(generate_fn=fail_fn),
    )
    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate_structured_from_video(
            _SampleSchema,
            "https://www.youtube.com/watch?v=aircAruvnKk",
            "Analyze",
        )
    assert exc_info.value.code == expected_code
    assert exc_info.value.http_status == expected_http
    assert secret not in str(exc_info.value)


def test_registry_accepts_literal_settings_without_cast() -> None:
    from app.core.config import Settings

    s = Settings(
        llm_provider="gemini",
        gemini_api_key="test-k",
        platform_api_keys_enabled=True,
        _env_file=None,  # type: ignore[call-arg]
    )
    provider = create_llm_provider_from_settings(s)
    assert isinstance(provider, GeminiLLMProvider)

    byok_only = Settings(
        llm_provider="gemini",
        gemini_api_key="test-k",
        platform_api_keys_enabled=False,
        _env_file=None,  # type: ignore[call-arg]
    )
    with pytest.raises(LLMError) as exc_info:
        create_llm_provider_from_settings(byok_only)
    assert exc_info.value.code == "byok_llm_required"
    assert exc_info.value.http_status == 403
