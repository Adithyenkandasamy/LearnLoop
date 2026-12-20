"""Repositories for watch intervals, video progress, daily sessions, streaks, and freezes."""

from datetime import date
from uuid import UUID

from app.models.progress import (
    DailyLearningSession,
    Streak,
    StreakFreeze,
    VideoWatchProgress,
    WatchInterval,
)
from app.repositories.base import UserScopedRepository


class WatchIntervalRepository(UserScopedRepository[WatchInterval]):
    model = WatchInterval

    def get_by_idempotency_key(
        self,
        user_id: UUID,
        session_id: str,
        sequence_num: int,
    ) -> WatchInterval | None:
        stmt = self._base_select(user_id).where(
            WatchInterval.session_id == session_id,
            WatchInterval.sequence_num == sequence_num,
        )
        return self.db.scalar(stmt)

    def list_for_video(self, user_id: UUID, video_id: UUID) -> list[WatchInterval]:
        stmt = (
            self._base_select(user_id)
            .where(WatchInterval.video_id == video_id)
            .order_by(WatchInterval.recorded_at)
        )
        return list(self.db.scalars(stmt).all())


class VideoWatchProgressRepository(UserScopedRepository[VideoWatchProgress]):
    model = VideoWatchProgress

    def get_for_video(self, user_id: UUID, video_id: UUID) -> VideoWatchProgress | None:
        stmt = self._base_select(user_id).where(VideoWatchProgress.video_id == video_id)
        return self.db.scalar(stmt)

    def get_or_create(self, user_id: UUID, video_id: UUID) -> VideoWatchProgress:
        existing = self.get_for_video(user_id, video_id)
        if existing is not None:
            return existing
        return self.add(VideoWatchProgress(user_id=user_id, video_id=video_id))


class DailyLearningSessionRepository(UserScopedRepository[DailyLearningSession]):
    model = DailyLearningSession

    def get_for_date(self, user_id: UUID, local_date: date) -> DailyLearningSession | None:
        stmt = self._base_select(user_id).where(DailyLearningSession.local_date == local_date)
        return self.db.scalar(stmt)

    def list_in_range(
        self,
        user_id: UUID,
        start_date: date,
        end_date: date,
    ) -> list[DailyLearningSession]:
        stmt = (
            self._base_select(user_id)
            .where(
                DailyLearningSession.local_date >= start_date,
                DailyLearningSession.local_date <= end_date,
            )
            .order_by(DailyLearningSession.local_date)
        )
        return list(self.db.scalars(stmt).all())


class StreakRepository(UserScopedRepository[Streak]):
    model = Streak

    def get_for_user(self, user_id: UUID) -> Streak | None:
        return self.db.scalar(self._base_select(user_id))

    def get_or_create(self, user_id: UUID) -> Streak:
        existing = self.get_for_user(user_id)
        if existing is not None:
            return existing
        return self.add(Streak(user_id=user_id))


class StreakFreezeRepository(UserScopedRepository[StreakFreeze]):
    model = StreakFreeze

    def list_in_range(
        self,
        user_id: UUID,
        start_date: date,
        end_date: date,
    ) -> list[StreakFreeze]:
        stmt = (
            self._base_select(user_id)
            .where(
                StreakFreeze.local_date >= start_date,
                StreakFreeze.local_date <= end_date,
            )
            .order_by(StreakFreeze.local_date)
        )
        return list(self.db.scalars(stmt).all())
