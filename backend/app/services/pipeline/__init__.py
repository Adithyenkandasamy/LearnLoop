"""Multi-pass resumable transcript-to-course pipeline."""

from app.services.pipeline.chunker import (
    TranscriptChunk,
    chunk_transcript,
    estimate_tokens,
    format_timestamp,
)
from app.services.pipeline.prompts import (
    PROMPT_VERSION,
    compute_cache_key,
)
from app.services.pipeline.runner import PipelineRunner
from app.services.pipeline.types import (
    ChunkOutline,
    LessonNote,
    LessonQuiz,
    PipelineCheckpoint,
    PipelineResult,
    PipelineStage,
    QuizQuestionCandidate,
    RawSubtopic,
    RawTopic,
    ReconciledOutline,
    ValidatedSubtopic,
    ValidatedTopic,
    ValidationIssue,
    ValidationResult,
    VerifiedQuizQuestion,
)
from app.services.pipeline.validator import (
    snap_timestamp_to_segments,
    validate_and_snap_outline,
    verify_quiz_question,
)
from app.services.pipeline.video_runner import (
    VIDEO_PROMPT_VERSION,
    VideoAnalysisCheckpoint,
    VideoAnalysisInput,
    VideoAnalysisRunner,
    VideoWindow,
    build_video_cache_key,
    build_video_windows,
)

__all__ = [
    "PROMPT_VERSION",
    "VIDEO_PROMPT_VERSION",
    "ChunkOutline",
    "LessonNote",
    "LessonQuiz",
    "PipelineCheckpoint",
    "PipelineResult",
    "PipelineRunner",
    "PipelineStage",
    "QuizQuestionCandidate",
    "RawSubtopic",
    "RawTopic",
    "ReconciledOutline",
    "TranscriptChunk",
    "ValidatedSubtopic",
    "ValidatedTopic",
    "ValidationIssue",
    "ValidationResult",
    "VerifiedQuizQuestion",
    "VideoAnalysisCheckpoint",
    "VideoAnalysisInput",
    "VideoAnalysisRunner",
    "VideoWindow",
    "build_video_cache_key",
    "build_video_windows",
    "chunk_transcript",
    "compute_cache_key",
    "estimate_tokens",
    "format_timestamp",
    "snap_timestamp_to_segments",
    "validate_and_snap_outline",
    "verify_quiz_question",
]
