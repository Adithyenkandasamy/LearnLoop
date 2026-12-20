"""Quiz retrieval, server-side grading, explanations, evidence timestamps, and history."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.errors import NotFoundError
from app.models.auth import User
from app.models.learning import Quiz, QuizAttempt
from app.models.progress import DailyLearningSession
from app.repositories.auth import UserPreferencesRepository
from app.repositories.curriculum import LessonRepository
from app.repositories.learning import (
    QuizAttemptRepository,
    QuizQuestionRepository,
    QuizRepository,
)
from app.repositories.progress import DailyLearningSessionRepository
from app.schemas.learning import (
    QuizAttemptRead,
    QuizQuestionPublicRead,
    QuizSubmitRequest,
)
from app.services.progress.streaks import record_learning_event

router = APIRouter(tags=["quizzes"])


def _serialize_public_quiz(db: Session, user_id: UUID, quiz: Quiz) -> dict[str, object]:
    questions = QuizQuestionRepository(db).list_for_quiz(user_id, quiz.id)
    attempts = QuizAttemptRepository(db).list_for_quiz(user_id, quiz.id)
    return {
        "id": str(quiz.id),
        "course_id": str(quiz.course_id),
        "topic_id": str(quiz.topic_id) if quiz.topic_id else None,
        "lesson_id": str(quiz.lesson_id) if quiz.lesson_id else None,
        "title": quiz.title,
        "description": quiz.description,
        "difficulty": quiz.difficulty.value,
        "is_ai_generated": quiz.is_ai_generated,
        "questions": [
            QuizQuestionPublicRead.model_validate(q).model_dump(mode="json") for q in questions
        ],
        "attempts": [QuizAttemptRead.model_validate(a).model_dump(mode="json") for a in attempts],
    }


@router.get("/lessons/{lesson_id}/quiz")
def get_quiz_for_lesson(
    lesson_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    lesson = LessonRepository(db).get_or_raise(user.id, lesson_id)
    quizzes = QuizRepository(db).list_for_course(
        user.id, lesson.course_id, topic_id=lesson.topic_id
    )
    quiz = next(
        (q for q in quizzes if q.lesson_id == lesson.id),
        quizzes[0] if quizzes else None,
    )
    if quiz is None:
        raise NotFoundError("No quiz available for this lesson", code="quiz_not_found")
    return _serialize_public_quiz(db, user.id, quiz)


@router.get("/quizzes/{quiz_id}")
def get_quiz(
    quiz_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    quiz = QuizRepository(db).get_or_raise(user.id, quiz_id)
    return _serialize_public_quiz(db, user.id, quiz)


@router.post("/quizzes/{quiz_id}/submit", status_code=201)
def submit_quiz_attempt(
    quiz_id: UUID,
    payload: QuizSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Grade answers server-side and return explanations with evidence timestamps."""
    quiz = QuizRepository(db).get_or_raise(user.id, quiz_id)
    questions = QuizQuestionRepository(db).list_for_quiz(user.id, quiz.id)
    total = len(questions)
    correct_count = 0
    results: list[dict[str, object]] = []

    for q in questions:
        submitted = payload.answers.get(str(q.id), "")
        is_correct = submitted.strip().lower() == q.correct_answer.strip().lower()
        if is_correct:
            correct_count += 1
        results.append(
            {
                "question_id": str(q.id),
                "prompt": q.prompt,
                "submitted_answer": submitted,
                "correct_answer": q.correct_answer,
                "is_correct": is_correct,
                "explanation": q.explanation,
                "evidence_quote": q.evidence_quote,
                "evidence_timestamp_seconds": q.evidence_timestamp_seconds,
            }
        )

    score_pct = round((correct_count / total) * 100.0, 2) if total > 0 else 0.0
    attempt = QuizAttemptRepository(db).add(
        QuizAttempt(
            user_id=user.id,
            quiz_id=quiz.id,
            answers=dict(payload.answers),
            correct_count=correct_count,
            total_questions=total,
            score_pct=score_pct,
        )
    )

    prefs = UserPreferencesRepository(db).get_or_create(user.id)
    ev = record_learning_event(datetime.now(UTC), prefs.timezone, 0.0)
    sess_repo = DailyLearningSessionRepository(db)
    session_row = sess_repo.get_for_date(user.id, ev.local_date)
    if session_row is None:
        sess_repo.add(
            DailyLearningSession(
                user_id=user.id,
                local_date=ev.local_date,
                timezone_at_event=ev.timezone_name,
                goal_minutes=prefs.daily_goal_minutes,
                quizzes_completed=1,
            )
        )
    else:
        session_row.quizzes_completed += 1

    db.commit()
    db.refresh(attempt)
    return {
        "attempt": QuizAttemptRead.model_validate(attempt).model_dump(mode="json"),
        "passed": score_pct >= 70.0,
        "results": results,
    }


@router.get("/quizzes/{quiz_id}/attempts", response_model=list[QuizAttemptRead])
def list_quiz_attempts(
    quiz_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuizAttemptRead]:
    QuizRepository(db).get_or_raise(user.id, quiz_id)
    attempts = QuizAttemptRepository(db).list_for_quiz(user.id, quiz_id)
    return [QuizAttemptRead.model_validate(a) for a in attempts]
