"""Repositories for topics, subtopics, and lessons."""

from uuid import UUID

from app.models.curriculum import Lesson, Subtopic, Topic
from app.repositories.base import UserScopedRepository


class TopicRepository(UserScopedRepository[Topic]):
    model = Topic

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[Topic]:
        stmt = (
            self._base_select(user_id)
            .where(Topic.course_id == course_id)
            .order_by(Topic.order_index)
        )
        return list(self.db.scalars(stmt).all())


class SubtopicRepository(UserScopedRepository[Subtopic]):
    model = Subtopic

    def list_for_topic(self, user_id: UUID, topic_id: UUID) -> list[Subtopic]:
        stmt = (
            self._base_select(user_id)
            .where(Subtopic.topic_id == topic_id)
            .order_by(Subtopic.order_index)
        )
        return list(self.db.scalars(stmt).all())

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[Subtopic]:
        stmt = (
            self._base_select(user_id)
            .where(Subtopic.course_id == course_id)
            .order_by(Subtopic.topic_id, Subtopic.order_index)
        )
        return list(self.db.scalars(stmt).all())


class LessonRepository(UserScopedRepository[Lesson]):
    model = Lesson

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[Lesson]:
        stmt = (
            self._base_select(user_id)
            .where(Lesson.course_id == course_id)
            .order_by(Lesson.order_index)
        )
        return list(self.db.scalars(stmt).all())

    def list_for_topic(self, user_id: UUID, topic_id: UUID) -> list[Lesson]:
        stmt = (
            self._base_select(user_id)
            .where(Lesson.topic_id == topic_id)
            .order_by(Lesson.order_index)
        )
        return list(self.db.scalars(stmt).all())
