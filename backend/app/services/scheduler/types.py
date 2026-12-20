"""Dataclass contracts for deterministic study scheduling."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

ReasonCode = Literal[
    "target_fit",
    "overflow_tolerance",
    "short_topic_grouped",
    "long_topic_split",
    "prerequisite_enforced",
    "final_day_rebalanced",
    "manual_move",
    "completed_locked",
]


@dataclass(frozen=True, slots=True)
class SubtopicSpec:
    id: str
    title: str
    start_seconds: int
    end_seconds: int

    def __post_init__(self) -> None:
        if self.end_seconds <= self.start_seconds:
            raise ValueError(
                f"Subtopic '{self.id}' requires end_seconds > start_seconds "
                f"({self.start_seconds} >= {self.end_seconds})."
            )

    @property
    def duration_seconds(self) -> int:
        return self.end_seconds - self.start_seconds


@dataclass(frozen=True, slots=True)
class TopicSpec:
    id: str
    title: str
    order_index: int
    start_seconds: int
    end_seconds: int
    subtopics: list[SubtopicSpec] = field(default_factory=list)
    prerequisite_ids: list[str] = field(default_factory=list)
    lesson_id: str | None = None

    def __post_init__(self) -> None:
        if self.end_seconds <= self.start_seconds:
            raise ValueError(
                f"Topic '{self.id}' requires end_seconds > start_seconds "
                f"({self.start_seconds} >= {self.end_seconds})."
            )

    @property
    def duration_seconds(self) -> int:
        return self.end_seconds - self.start_seconds


@dataclass(frozen=True, slots=True)
class ScheduleConfig:
    target_minutes: int = 60
    overflow_tolerance: float = 0.35
    split_threshold_ratio: float = 1.5
    min_part_minutes: int = 10
    short_topic_minutes: int = 8
    rebalance_final_days: bool = True
    start_date: date | None = None
    study_weekdays: frozenset[int] | None = None

    def __post_init__(self) -> None:
        if self.target_minutes <= 0:
            raise ValueError("target_minutes must be positive.")
        if self.overflow_tolerance < 0:
            raise ValueError("overflow_tolerance cannot be negative.")
        if self.split_threshold_ratio < 1.0:
            raise ValueError("split_threshold_ratio must be >= 1.0.")
        if self.min_part_minutes < 1:
            raise ValueError("min_part_minutes must be >= 1.")
        if self.study_weekdays is not None and not self.study_weekdays:
            raise ValueError("study_weekdays cannot be empty when specified.")

    @property
    def target_seconds(self) -> int:
        return self.target_minutes * 60

    @property
    def max_day_seconds(self) -> int:
        return round(self.target_seconds * (1.0 + self.overflow_tolerance))


@dataclass(slots=True)
class ScheduledItem:
    topic_id: str
    title: str
    display_title: str
    start_seconds: int
    end_seconds: int
    duration_seconds: int
    part_index: int | None = None
    part_total: int | None = None
    subtopic_ids: list[str] = field(default_factory=list)
    reason_codes: list[ReasonCode] = field(default_factory=list)
    explanation: str = ""
    is_completed: bool = False
    is_manual: bool = False
    lesson_id: str | None = None


@dataclass(slots=True)
class ScheduledDay:
    day_number: int
    study_date: date | None
    items: list[ScheduledItem]
    total_seconds: int
    target_seconds: int
    overflow_seconds: int
    is_completed: bool = False
    reason_codes: list[ReasonCode] = field(default_factory=list)
    explanation: str = ""


@dataclass(slots=True)
class SchedulePlan:
    days: list[ScheduledDay]
    config: ScheduleConfig
    total_seconds: int
    unscheduled_topic_ids: list[str] = field(default_factory=list)
