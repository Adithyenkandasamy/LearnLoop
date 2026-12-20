"""Repositories for study schedules, days, items, and processing jobs."""

from datetime import date
from uuid import UUID

from sqlalchemy import desc

from app.models.enums import ScheduleStatus
from app.models.schedule import ProcessingJob, ScheduleDay, ScheduleDayItem, StudySchedule
from app.repositories.base import UserScopedRepository


class StudyScheduleRepository(UserScopedRepository[StudySchedule]):
    model = StudySchedule

    def get_active_for_course(self, user_id: UUID, course_id: UUID) -> StudySchedule | None:
        stmt = (
            self._base_select(user_id)
            .where(
                StudySchedule.course_id == course_id,
                StudySchedule.status == ScheduleStatus.ACTIVE,
            )
            .order_by(desc(StudySchedule.version))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[StudySchedule]:
        stmt = (
            self._base_select(user_id)
            .where(StudySchedule.course_id == course_id)
            .order_by(desc(StudySchedule.version))
        )
        return list(self.db.scalars(stmt).all())


class ScheduleDayRepository(UserScopedRepository[ScheduleDay]):
    model = ScheduleDay

    def list_for_schedule(self, user_id: UUID, schedule_id: UUID) -> list[ScheduleDay]:
        stmt = (
            self._base_select(user_id)
            .where(ScheduleDay.schedule_id == schedule_id)
            .order_by(ScheduleDay.day_number)
        )
        return list(self.db.scalars(stmt).all())

    def list_for_date(self, user_id: UUID, target_date: date) -> list[ScheduleDay]:
        stmt = (
            self._base_select(user_id)
            .where(ScheduleDay.scheduled_date == target_date)
            .order_by(ScheduleDay.day_number)
        )
        return list(self.db.scalars(stmt).all())


class ScheduleDayItemRepository(UserScopedRepository[ScheduleDayItem]):
    model = ScheduleDayItem

    def list_for_day(self, user_id: UUID, schedule_day_id: UUID) -> list[ScheduleDayItem]:
        stmt = (
            self._base_select(user_id)
            .where(ScheduleDayItem.schedule_day_id == schedule_day_id)
            .order_by(ScheduleDayItem.order_index)
        )
        return list(self.db.scalars(stmt).all())


class ProcessingJobRepository(UserScopedRepository[ProcessingJob]):
    model = ProcessingJob

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[ProcessingJob]:
        stmt = (
            self._base_select(user_id)
            .where(ProcessingJob.course_id == course_id)
            .order_by(desc(ProcessingJob.created_at))
        )
        return list(self.db.scalars(stmt).all())

    def get_latest_for_course(self, user_id: UUID, course_id: UUID) -> ProcessingJob | None:
        stmt = (
            self._base_select(user_id)
            .where(ProcessingJob.course_id == course_id)
            .order_by(desc(ProcessingJob.created_at))
            .limit(1)
        )
        return self.db.scalar(stmt)
