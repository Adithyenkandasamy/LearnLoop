"""Study schedule routes: get active, generate/recompute, move topic, reset, adjust target."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.errors import NotFoundError, ValidationError
from app.models.auth import User
from app.models.enums import ScheduleDayStatus, ScheduleItemType, ScheduleStatus
from app.models.schedule import ScheduleDay, ScheduleDayItem, StudySchedule
from app.repositories.auth import UserPreferencesRepository
from app.repositories.course import CourseRepository
from app.repositories.curriculum import LessonRepository, SubtopicRepository, TopicRepository
from app.repositories.schedule import (
    ScheduleDayItemRepository,
    ScheduleDayRepository,
    StudyScheduleRepository,
)
from app.schemas.schedule import ScheduleDayItemRead, ScheduleDayRead, StudyScheduleRead
from app.services.scheduler.dp_scheduler import schedule_topics
from app.services.scheduler.manual_adjust import (
    ScheduleAdjustmentError,
    move_topic_to_day,
    recompute_uncompleted_days,
    reset_schedule,
)
from app.services.scheduler.types import (
    ScheduleConfig,
    ScheduledDay,
    ScheduledItem,
    SchedulePlan,
    SubtopicSpec,
    TopicSpec,
)

router = APIRouter(prefix="/courses/{course_id}/schedule", tags=["schedule"])


class ScheduleGeneratePayload(BaseModel):
    target_daily_minutes: int = Field(ge=5, le=600)
    tolerance_pct: int = Field(default=35, ge=0, le=100)
    study_weekdays: list[int] | None = None
    start_date: date | None = None
    recompute_uncompleted_only: bool = True


class ScheduleMoveTopicPayload(BaseModel):
    topic_id: UUID
    target_day_number: int = Field(ge=1)


class ScheduleTargetPatchPayload(BaseModel):
    target_daily_minutes: int = Field(ge=5, le=600)
    study_weekdays: list[int] | None = None


def _parse_weekdays(raw: list[int] | None) -> frozenset[int] | None:
    if raw is None:
        return None
    cleaned = frozenset(int(d) for d in raw)
    if not cleaned or any(d < 0 or d > 6 for d in cleaned):
        raise ValidationError("study_weekdays must contain integers from 0 (Mon) to 6 (Sun).")
    return cleaned


def _build_topic_specs(db: Session, user_id: UUID, course_id: UUID) -> list[TopicSpec]:
    topics = TopicRepository(db).list_for_course(user_id, course_id)
    subtopics = SubtopicRepository(db).list_for_course(user_id, course_id)
    lessons = LessonRepository(db).list_for_course(user_id, course_id)

    subs_by_topic: dict[UUID, list[SubtopicSpec]] = {}
    for s in subtopics:
        s_start = int(s.start_seconds)
        s_end = max(int(s.end_seconds), s_start + 1)
        subs_by_topic.setdefault(s.topic_id, []).append(
            SubtopicSpec(id=str(s.id), title=s.title, start_seconds=s_start, end_seconds=s_end)
        )
    lesson_by_topic = {ls.topic_id: str(ls.id) for ls in lessons}

    specs: list[TopicSpec] = []
    for t in topics:
        t_start = int(t.start_seconds)
        t_end = max(int(t.end_seconds), t_start + 1)
        specs.append(
            TopicSpec(
                id=str(t.id),
                title=t.title,
                order_index=t.order_index,
                start_seconds=t_start,
                end_seconds=t_end,
                subtopics=subs_by_topic.get(t.id, []),
                prerequisite_ids=list(t.prerequisite_topic_ids or []),
                lesson_id=lesson_by_topic.get(t.id),
            )
        )
    return specs


def _schedule_to_plan(db: Session, user_id: UUID, sched: StudySchedule) -> SchedulePlan:
    day_repo = ScheduleDayRepository(db)
    item_repo = ScheduleDayItemRepository(db)
    days_out: list[ScheduledDay] = []
    for d in day_repo.list_for_schedule(user_id, sched.id):
        items_out = [
            ScheduledItem(
                topic_id=str(i.topic_id),
                title=i.title,
                display_title=i.title,
                start_seconds=int(i.start_seconds),
                end_seconds=max(int(i.end_seconds), int(i.start_seconds) + 1),
                duration_seconds=max(int(i.duration_seconds), 1),
                is_completed=i.is_completed,
                is_manual=i.is_pinned,
                lesson_id=str(i.lesson_id) if i.lesson_id else None,
            )
            for i in item_repo.list_for_day(user_id, d.id)
        ]
        days_out.append(
            ScheduledDay(
                day_number=d.day_number,
                study_date=d.scheduled_date,
                items=items_out,
                total_seconds=int(d.total_duration_seconds),
                target_seconds=sched.target_daily_minutes * 60,
                overflow_seconds=int(d.overflow_seconds),
                is_completed=d.status == ScheduleDayStatus.COMPLETED,
                explanation=d.explanation or "",
            )
        )
    cfg = ScheduleConfig(
        target_minutes=sched.target_daily_minutes,
        overflow_tolerance=sched.tolerance_pct / 100.0,
        start_date=sched.start_date,
    )
    return SchedulePlan(days=days_out, config=cfg, total_seconds=int(sched.total_duration_seconds))


def _persist_plan(
    db: Session,
    user_id: UUID,
    course_id: UUID,
    plan: SchedulePlan,
    tolerance_pct: int,
) -> StudySchedule:
    sched_repo = StudyScheduleRepository(db)
    existing = sched_repo.list_for_course(user_id, course_id)
    next_version = max((s.version for s in existing), default=0) + 1
    for prev in existing:
        if prev.status == ScheduleStatus.ACTIVE:
            prev.status = ScheduleStatus.SUPERSEDED

    sched = sched_repo.add(
        StudySchedule(
            user_id=user_id,
            course_id=course_id,
            version=next_version,
            status=ScheduleStatus.ACTIVE,
            target_daily_minutes=plan.config.target_minutes,
            tolerance_pct=tolerance_pct,
            start_date=plan.config.start_date,
            total_days=len(plan.days),
            total_duration_seconds=float(plan.total_seconds),
        )
    )
    for d in plan.days:
        day_row = ScheduleDay(
            user_id=user_id,
            schedule_id=sched.id,
            day_number=d.day_number,
            scheduled_date=d.study_date,
            title=f"Day {d.day_number}",
            total_duration_seconds=float(d.total_seconds),
            is_overflow=d.overflow_seconds > 0,
            overflow_seconds=float(d.overflow_seconds),
            reason_code=",".join(d.reason_codes) if d.reason_codes else None,
            explanation=d.explanation,
            status=ScheduleDayStatus.COMPLETED if d.is_completed else ScheduleDayStatus.PENDING,
        )
        db.add(day_row)
        db.flush()
        for idx, item in enumerate(d.items):
            db.add(
                ScheduleDayItem(
                    user_id=user_id,
                    schedule_day_id=day_row.id,
                    topic_id=UUID(item.topic_id),
                    lesson_id=UUID(item.lesson_id) if item.lesson_id else None,
                    item_type=(
                        ScheduleItemType.SUBTOPIC_PART
                        if item.part_index is not None
                        else ScheduleItemType.TOPIC
                    ),
                    title=item.display_title[:240],
                    part_label=(
                        f"Part {item.part_index} of {item.part_total}"
                        if item.part_index and item.part_total
                        else None
                    ),
                    order_index=idx,
                    start_seconds=float(item.start_seconds),
                    end_seconds=float(item.end_seconds),
                    duration_seconds=float(item.duration_seconds),
                    is_completed=item.is_completed,
                    is_pinned=item.is_manual,
                )
            )
    return sched


def _serialize_schedule(db: Session, user_id: UUID, sched: StudySchedule) -> StudyScheduleRead:
    days_out: list[ScheduleDayRead] = []
    for d in ScheduleDayRepository(db).list_for_schedule(user_id, sched.id):
        items = [
            ScheduleDayItemRead.model_validate(i)
            for i in ScheduleDayItemRepository(db).list_for_day(user_id, d.id)
        ]
        days_out.append(
            ScheduleDayRead(
                id=d.id,
                schedule_id=d.schedule_id,
                day_number=d.day_number,
                scheduled_date=d.scheduled_date,
                title=d.title,
                total_duration_seconds=d.total_duration_seconds,
                is_overflow=d.is_overflow,
                overflow_seconds=d.overflow_seconds,
                reason_code=d.reason_code,
                explanation=d.explanation,
                status=d.status,
                completed_at=d.completed_at,
                created_at=d.created_at,
                updated_at=d.updated_at,
                items=items,
            )
        )
    return StudyScheduleRead(
        id=sched.id,
        user_id=sched.user_id,
        course_id=sched.course_id,
        version=sched.version,
        status=sched.status,
        target_daily_minutes=sched.target_daily_minutes,
        tolerance_pct=sched.tolerance_pct,
        start_date=sched.start_date,
        total_days=sched.total_days,
        total_duration_seconds=sched.total_duration_seconds,
        algorithm_version=sched.algorithm_version,
        created_at=sched.created_at,
        updated_at=sched.updated_at,
        days=days_out,
    )


@router.get("", response_model=StudyScheduleRead)
def get_active_schedule(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyScheduleRead:
    CourseRepository(db).get_or_raise(user.id, course_id)
    sched = StudyScheduleRepository(db).get_active_for_course(user.id, course_id)
    if sched is None:
        raise NotFoundError("No active schedule for course", code="schedule_not_found")
    return _serialize_schedule(db, user.id, sched)


@router.post("/generate", response_model=StudyScheduleRead, status_code=201)
def generate_schedule(
    course_id: UUID,
    payload: ScheduleGeneratePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyScheduleRead:
    course = CourseRepository(db).get_or_raise(user.id, course_id)
    specs = _build_topic_specs(db, user.id, course_id)
    if not specs:
        raise ValidationError("Course has no topics to schedule yet.", code="no_topics")
    weekdays = _parse_weekdays(payload.study_weekdays)
    if weekdays is None:
        prefs = UserPreferencesRepository(db).get_for_user(user.id)
        if prefs and prefs.preferred_study_days:
            weekdays = frozenset(int(d) for d in prefs.preferred_study_days)
    cfg = ScheduleConfig(
        target_minutes=payload.target_daily_minutes,
        overflow_tolerance=payload.tolerance_pct / 100.0,
        start_date=payload.start_date,
        study_weekdays=weekdays,
    )
    active = StudyScheduleRepository(db).get_active_for_course(user.id, course_id)
    if active is not None and payload.recompute_uncompleted_only:
        current_plan = _schedule_to_plan(db, user.id, active)
        plan = recompute_uncompleted_days(current_plan, specs, config=cfg)
    else:
        plan = schedule_topics(specs, cfg)
    course.daily_target_minutes = payload.target_daily_minutes
    sched = _persist_plan(db, user.id, course_id, plan, payload.tolerance_pct)
    db.commit()
    return _serialize_schedule(db, user.id, sched)


@router.post("/move", response_model=StudyScheduleRead)
def move_topic(
    course_id: UUID,
    payload: ScheduleMoveTopicPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyScheduleRead:
    CourseRepository(db).get_or_raise(user.id, course_id)
    active = StudyScheduleRepository(db).get_active_for_course(user.id, course_id)
    if active is None:
        raise NotFoundError("No active schedule for course", code="schedule_not_found")
    try:
        updated_plan = move_topic_to_day(
            _schedule_to_plan(db, user.id, active),
            str(payload.topic_id),
            payload.target_day_number,
        )
    except ScheduleAdjustmentError as exc:
        raise ValidationError(str(exc), code="schedule_adjustment_invalid") from exc
    sched = _persist_plan(db, user.id, course_id, updated_plan, active.tolerance_pct)
    db.commit()
    return _serialize_schedule(db, user.id, sched)


@router.post("/reset", response_model=StudyScheduleRead)
def reset_course_schedule(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyScheduleRead:
    course = CourseRepository(db).get_or_raise(user.id, course_id)
    specs = _build_topic_specs(db, user.id, course_id)
    if not specs:
        raise ValidationError("Course has no topics to schedule yet.", code="no_topics")
    active = StudyScheduleRepository(db).get_active_for_course(user.id, course_id)
    tolerance_pct = active.tolerance_pct if active else 35
    cfg = ScheduleConfig(
        target_minutes=course.daily_target_minutes,
        overflow_tolerance=tolerance_pct / 100.0,
        start_date=active.start_date if active else None,
    )
    plan = reset_schedule(specs, cfg)
    sched = _persist_plan(db, user.id, course_id, plan, tolerance_pct)
    db.commit()
    return _serialize_schedule(db, user.id, sched)


@router.patch("/target", response_model=StudyScheduleRead)
def update_schedule_target(
    course_id: UUID,
    payload: ScheduleTargetPatchPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudyScheduleRead:
    course = CourseRepository(db).get_or_raise(user.id, course_id)
    active = StudyScheduleRepository(db).get_active_for_course(user.id, course_id)
    if active is None:
        raise NotFoundError("No active schedule for course", code="schedule_not_found")
    specs = _build_topic_specs(db, user.id, course_id)
    weekdays = _parse_weekdays(payload.study_weekdays)
    cfg = ScheduleConfig(
        target_minutes=payload.target_daily_minutes,
        overflow_tolerance=active.tolerance_pct / 100.0,
        start_date=active.start_date,
        study_weekdays=weekdays,
    )
    plan = recompute_uncompleted_days(_schedule_to_plan(db, user.id, active), specs, config=cfg)
    course.daily_target_minutes = payload.target_daily_minutes
    sched = _persist_plan(db, user.id, course_id, plan, active.tolerance_pct)
    db.commit()
    return _serialize_schedule(db, user.id, sched)
