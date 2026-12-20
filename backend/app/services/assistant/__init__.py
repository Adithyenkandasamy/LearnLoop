"""Grounded RAG course assistant with timestamp citation parsing and streaming."""

from app.services.assistant.service import (
    AssistantContext,
    AssistantResponse,
    Citation,
    CourseAssistantService,
    build_grounded_system_prompt,
    parse_timestamp_citations,
    slice_transcript_for_lesson,
)

__all__ = [
    "AssistantContext",
    "AssistantResponse",
    "Citation",
    "CourseAssistantService",
    "build_grounded_system_prompt",
    "parse_timestamp_citations",
    "slice_transcript_for_lesson",
]
