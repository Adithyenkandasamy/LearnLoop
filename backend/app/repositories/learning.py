"""Repositories for notes, quizzes, quiz questions, attempts, and assistant chats."""

from uuid import UUID

from sqlalchemy import desc

from app.models.learning import (
    AssistantConversation,
    AssistantMessage,
    Note,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from app.repositories.base import UserScopedRepository


class NoteRepository(UserScopedRepository[Note]):
    model = Note

    def list_for_course(
        self,
        user_id: UUID,
        course_id: UUID,
        *,
        topic_id: UUID | None = None,
        lesson_id: UUID | None = None,
    ) -> list[Note]:
        stmt = self._base_select(user_id).where(Note.course_id == course_id)
        if topic_id is not None:
            stmt = stmt.where(Note.topic_id == topic_id)
        if lesson_id is not None:
            stmt = stmt.where(Note.lesson_id == lesson_id)
        stmt = stmt.order_by(desc(Note.is_pinned), desc(Note.updated_at))
        return list(self.db.scalars(stmt).all())


class QuizRepository(UserScopedRepository[Quiz]):
    model = Quiz

    def list_for_course(
        self,
        user_id: UUID,
        course_id: UUID,
        *,
        topic_id: UUID | None = None,
    ) -> list[Quiz]:
        stmt = self._base_select(user_id).where(Quiz.course_id == course_id)
        if topic_id is not None:
            stmt = stmt.where(Quiz.topic_id == topic_id)
        stmt = stmt.order_by(desc(Quiz.created_at))
        return list(self.db.scalars(stmt).all())


class QuizQuestionRepository(UserScopedRepository[QuizQuestion]):
    model = QuizQuestion

    def list_for_quiz(self, user_id: UUID, quiz_id: UUID) -> list[QuizQuestion]:
        stmt = (
            self._base_select(user_id)
            .where(QuizQuestion.quiz_id == quiz_id)
            .order_by(QuizQuestion.order_index)
        )
        return list(self.db.scalars(stmt).all())


class QuizAttemptRepository(UserScopedRepository[QuizAttempt]):
    model = QuizAttempt

    def list_for_quiz(self, user_id: UUID, quiz_id: UUID) -> list[QuizAttempt]:
        stmt = (
            self._base_select(user_id)
            .where(QuizAttempt.quiz_id == quiz_id)
            .order_by(desc(QuizAttempt.completed_at))
        )
        return list(self.db.scalars(stmt).all())


class AssistantConversationRepository(UserScopedRepository[AssistantConversation]):
    model = AssistantConversation

    def list_for_course(self, user_id: UUID, course_id: UUID) -> list[AssistantConversation]:
        stmt = (
            self._base_select(user_id)
            .where(AssistantConversation.course_id == course_id)
            .order_by(desc(AssistantConversation.updated_at))
        )
        return list(self.db.scalars(stmt).all())


class AssistantMessageRepository(UserScopedRepository[AssistantMessage]):
    model = AssistantMessage

    def list_for_conversation(
        self,
        user_id: UUID,
        conversation_id: UUID,
    ) -> list[AssistantMessage]:
        stmt = (
            self._base_select(user_id)
            .where(AssistantMessage.conversation_id == conversation_id)
            .order_by(AssistantMessage.created_at)
        )
        return list(self.db.scalars(stmt).all())
