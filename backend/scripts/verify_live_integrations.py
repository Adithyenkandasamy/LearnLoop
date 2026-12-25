"""CLI to verify live YouTube, transcript, and Gemini/Claude LLM integrations.

Usage (from backend/):
    python -m scripts.verify_live_integrations --video-url <URL> [--playlist-url <URL>]
        [--transcript file.srt] [--provider gemini|claude] [--skip-llm]

Never prints secret values and never fakes API output. Exits:
  0 - all requested checks executed and succeeded
  1 - a check encountered an error
  2 - one or more requested live checks were skipped due to missing API keys
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from urllib.parse import urlparse

from app.core.config import get_settings
from app.services.llm.provider import LLMError, LLMProvider
from app.services.llm.registry import create_llm_provider_from_settings
from app.services.pipeline.runner import PipelineRunner
from app.services.pipeline.video_runner import VideoAnalysisInput, VideoAnalysisRunner
from app.services.scheduler.dp_scheduler import schedule_topics
from app.services.scheduler.types import ScheduleConfig, SubtopicSpec, TopicSpec
from app.services.transcripts.parsers import detect_and_parse
from app.services.transcripts.provider import TranscriptData, TranscriptError
from app.services.youtube.client import YouTubeClient, YouTubeError
from app.services.youtube.url_parser import (
    InvalidYouTubeURLError,
    VideoChapter,
    parse_youtube_url,
)
from pydantic import BaseModel, Field


class _StructuredProbe(BaseModel):
    topic: str = Field(min_length=1)
    is_educational: bool
    key_terms: list[str] = Field(default_factory=list)


def _safe_url_label(raw_url: str | None) -> str:
    if not raw_url:
        return "UNSET"
    parsed = urlparse(raw_url)
    host = parsed.hostname or "(unknown-host)"
    port = f":{parsed.port}" if parsed.port else ""
    return f"SET ({parsed.scheme}://{host}{port})"


def _print_env_summary(provider: str) -> tuple[bool, bool]:
    settings = get_settings()
    yt_ok = bool(settings.youtube_api_key and settings.youtube_api_key.strip())
    gemini_ok = bool(settings.gemini_api_key and settings.gemini_api_key.strip())
    claude_ok = bool(settings.anthropic_api_key and settings.anthropic_api_key.strip())
    active_ok = gemini_ok if provider == "gemini" else claude_ok
    active_model = settings.gemini_model if provider == "gemini" else settings.anthropic_model
    print("=== Environment Configuration (no secret values printed) ===")
    print(f"  LLM_PROVIDER:      {provider} (active model={active_model})")
    print(f"  GEMINI_API_KEY:    {'SET' if gemini_ok else 'UNSET'} (model={settings.gemini_model})")
    claude_state = "SET" if claude_ok else "UNSET"
    print(f"  ANTHROPIC_API_KEY: {claude_state} (model={settings.anthropic_model})")
    print(f"  YOUTUBE_API_KEY:   {'SET' if yt_ok else 'UNSET'}")
    print(f"  DATABASE_URL:      {_safe_url_label(settings.database_url)}")
    print(f"  REDIS_URL:         {_safe_url_label(settings.redis_url)}")
    return yt_ok, active_ok


async def _check_youtube(
    url: str,
    *,
    label: str,
    yt_ok: bool,
    api_key: str | None,
) -> tuple[bool, bool, str | None, str | None, float | None, list[VideoChapter] | None]:
    """Return (had_error, skipped, id, title, duration_s, chapters)."""
    print(f"\n=== YouTube {label} Check ===")
    try:
        parsed_url = parse_youtube_url(url)
        print(f"  URL normalized: kind={parsed_url.kind} canonical={parsed_url.canonical_url}")
    except InvalidYouTubeURLError as exc:
        print(f"  ERROR: Invalid YouTube URL: {exc}")
        return True, False, None, None, None, None

    if not yt_ok:
        print("  SKIPPED (missing YOUTUBE_API_KEY)")
        return False, True, None, None, None, None

    client = YouTubeClient(api_key=api_key)
    try:
        if parsed_url.kind == "video" and parsed_url.video_id:
            meta = await client.get_video(parsed_url.video_id)
            print(f"  Title:        {meta.title}")
            print(f"  Channel:      {meta.channel_title}")
            print(f"  Published:    {meta.published_at}")
            print(f"  Duration:     {meta.duration_seconds}s")
            print(f"  Thumbnail:    {'present' if meta.thumbnail_url else 'none'}")
            print(f"  Chapters:     {len(meta.chapters)}")
            for ch in meta.chapters[:5]:
                print(f"    - [{ch.start_seconds}s] {ch.title}")
            duration_s = float(meta.duration_seconds) if meta.duration_seconds else None
            return False, False, parsed_url.video_id, meta.title, duration_s, meta.chapters or None
        if parsed_url.playlist_id:
            p_meta = await client.get_playlist(parsed_url.playlist_id)
            print(f"  Playlist:     {p_meta.title}")
            print(f"  Channel:      {p_meta.channel_title}")
            print(f"  Published:    {p_meta.published_at}")
            print(f"  Video count:  {len(p_meta.items)}")
            for item in p_meta.items[:5]:
                print(f"    - [{item.position}] {item.title} ({item.video_id})")
            return False, False, p_meta.playlist_id, p_meta.title, None, None
    except YouTubeError as exc:
        print(f"  ERROR ({exc.code}): {exc.message}")
        return True, False, None, None, None, None
    return True, False, None, None, None, None


async def _run_llm_checks(
    llm: LLMProvider,
    *,
    video_id: str,
    video_url: str,
    video_title: str,
    video_duration: float | None,
    chapters: list[VideoChapter] | None,
    transcript: TranscriptData | None,
) -> bool:
    """Run connectivity, structured output, and native video or transcript pipeline checks."""
    had_error = False
    print(f"\n=== LLM Connectivity Check ({llm.model_name}) ===")
    try:
        ping = await llm.generate_text("Reply with the single word OK.", max_tokens=64)
        print(
            f"  Text OK: {ping.value!r} "
            f"(in={ping.usage.input_tokens}, out={ping.usage.output_tokens})"
        )
    except LLMError as exc:
        print(f"  ERROR ({exc.code}): {exc.message}")
        return True

    print(f"\n=== Structured Output Check ({llm.model_name}) ===")
    try:
        probe = await llm.generate_structured(
            _StructuredProbe,
            "Describe the topic of a short lecture explaining gradient descent "
            "and list two key terms.",
            max_tokens=512,
        )
        print(
            f"  Structured OK: topic={probe.value.topic!r} "
            f"educational={probe.value.is_educational} terms={probe.value.key_terms} "
            f"(in={probe.usage.input_tokens}, out={probe.usage.output_tokens})"
        )
    except LLMError as exc:
        print(f"  ERROR ({exc.code}): {exc.message}")
        had_error = True

    if transcript is not None:
        print(f"\n=== Transcript Pipeline Check ({llm.model_name}) ===")
        runner = PipelineRunner(llm)
        try:
            result = await runner.run(
                video_id=video_id,
                title=video_title,
                transcript=transcript,
                video_duration_seconds=video_duration,
                chapters=chapters,
            )
        except LLMError as exc:
            print(f"  ERROR ({exc.code}): {exc.message}")
            return True
    else:
        print(f"\n=== Native Video Pipeline Check ({llm.model_name}) ===")
        if not hasattr(llm, "generate_structured_from_video"):
            print("  SKIPPED (active provider does not support native YouTube video input)")
            return had_error
        v_runner = VideoAnalysisRunner(llm)
        v_input = VideoAnalysisInput(
            video_id=video_id,
            video_url=video_url,
            title=video_title,
            duration_seconds=max(int(video_duration or 600), 60),
            chapters=chapters or [],
        )
        try:
            result = await v_runner.run(v_input)
        except LLMError as exc:
            print(f"  ERROR ({exc.code}): {exc.message}")
            return True

    total_q = sum(len(q.questions) for q in result.quizzes)
    verified_q = sum(1 for q in result.quizzes for item in q.questions if item.verified)
    print(f"  Analysis mode:    {result.analysis_mode}")
    print(f"  Topics extracted: {len(result.validation.topics)}")
    print(f"  Notes generated:  {len(result.notes)}")
    print(f"  Quizzes:          {len(result.quizzes)} ({verified_q}/{total_q} verified Qs)")
    print(f"  Validation ok:    {result.validation.is_valid}")
    print(f"  Token usage:      in={result.input_tokens} out={result.output_tokens}")
    specs: list[TopicSpec] = []
    for idx, topic in enumerate(result.validation.topics):
        print(
            f"    - {topic.title} [{topic.start_seconds}s-{topic.end_seconds}s] "
            f"({len(topic.subtopics)} subtopics)"
        )
        t_start = int(topic.start_seconds or 0)
        t_end = max(int(topic.end_seconds or (t_start + 60)), t_start + 1)
        subs = [
            SubtopicSpec(
                id=s.id,
                title=s.title,
                start_seconds=int(s.start_seconds or t_start),
                end_seconds=max(
                    int(s.end_seconds or (t_start + 30)),
                    int(s.start_seconds or t_start) + 1,
                ),
            )
            for s in topic.subtopics
        ]
        specs.append(
            TopicSpec(
                id=topic.id,
                title=topic.title,
                order_index=idx,
                start_seconds=t_start,
                end_seconds=t_end,
                subtopics=subs,
                prerequisite_ids=list(topic.prerequisite_ids),
            )
        )
    if specs:
        plan = schedule_topics(specs, ScheduleConfig(target_minutes=60))
        print(f"  Schedule preview: {len(plan.days)} day(s), total={plan.total_seconds}s")
    return had_error


async def _run_checks(args: argparse.Namespace) -> int:
    settings = get_settings()
    provider = (args.provider or settings.llm_provider).strip().lower()
    if provider not in ("gemini", "claude"):
        print(f"ERROR: Unsupported --provider {provider!r}; expected 'gemini' or 'claude'.")
        return 1

    yt_ok, active_llm_ok = _print_env_summary(provider)
    skipped_missing_key = False
    had_error = False

    v_err, v_skip, vid, vtitle, vdur, vch = await _check_youtube(
        args.video_url, label="Video", yt_ok=yt_ok, api_key=settings.youtube_api_key
    )
    had_error = had_error or v_err
    skipped_missing_key = skipped_missing_key or v_skip

    if args.playlist_url:
        p_err, p_skip, *_ = await _check_youtube(
            args.playlist_url, label="Playlist", yt_ok=yt_ok, api_key=settings.youtube_api_key
        )
        had_error = had_error or p_err
        skipped_missing_key = skipped_missing_key or p_skip

    transcript: TranscriptData | None = None
    if args.transcript:
        print("\n=== Transcript Parse Check ===")
        path = Path(args.transcript)
        if not path.is_file():
            print(f"  ERROR: Transcript file not found: {path}")
            return 1
        try:
            raw = path.read_text(encoding="utf-8-sig")
            transcript = detect_and_parse(raw, filename=path.name)
            print(f"  File:           {path.name}")
            print(f"  Format:         {transcript.source}")
            print(f"  has_timestamps: {transcript.has_timestamps}")
            print(f"  Segments:       {len(transcript.segments)}")
            print(f"  Words:          {len(transcript.full_text.split())}")
            print(f"  Duration:       {transcript.duration_seconds}")
            print(f"  Hash (prefix):  {transcript.transcript_hash[:16]}")
        except (OSError, UnicodeDecodeError, TranscriptError) as exc:
            print(f"  ERROR: Failed to parse transcript: {exc}")
            return 1

    if args.skip_llm:
        print("\n=== LLM Checks ===\n  SKIPPED (--skip-llm passed)")
    elif not active_llm_ok:
        req = "GEMINI_API_KEY" if provider == "gemini" else "ANTHROPIC_API_KEY"
        print(f"\n=== LLM Checks ===\n  SKIPPED (missing {req} for provider={provider})")
        skipped_missing_key = True
    else:
        # Standalone developer CLI script explicitly opts in to local .env keys.
        cli_settings = settings.model_copy(update={"platform_api_keys_enabled": True})
        llm = create_llm_provider_from_settings(cli_settings, provider_override=provider)
        llm_err = await _run_llm_checks(
            llm,
            video_id=vid or "local-video",
            video_url=args.video_url,
            video_title=vtitle or "Local Transcript Verification",
            video_duration=vdur,
            chapters=vch,
            transcript=transcript,
        )
        had_error = had_error or llm_err

    if had_error:
        return 1
    if skipped_missing_key:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify live LearnLoop integrations without faking responses."
    )
    parser.add_argument("--video-url", required=True, help="YouTube video or playlist URL.")
    parser.add_argument("--playlist-url", default=None, help="Optional YouTube playlist URL.")
    parser.add_argument(
        "--transcript",
        default=None,
        help="Optional local SRT/VTT/plain-text transcript path.",
    )
    parser.add_argument(
        "--provider",
        choices=("gemini", "claude"),
        default=None,
        help="Override LLM_PROVIDER for this verification run.",
    )
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Skip LLM connectivity, structured output, and transcript pipeline checks.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(_run_checks(args))


if __name__ == "__main__":
    raise SystemExit(main())
