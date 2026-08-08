"""
Statistics service — powers the right-hand dashboard panel and progress
charts (Words Learned, Today's Words, Mastered, Need Review, calendar).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.core.constants import LearningStatus
from app.database.unit_of_work import UnitOfWorkFactory


@dataclass(slots=True)
class DashboardStats:
    total_words: int
    words_added_today: int
    mastered: int
    need_review: int
    learning: int
    new: int
    reviews_last_7_days: int


class StatsService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def get_dashboard_stats(self) -> DashboardStats:
        now = dt.datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - dt.timedelta(days=7)

        with self._uow_factory() as uow:
            total = uow.words.count()
            recent = uow.words.list_recent(limit=1000)
            added_today = sum(1 for w in recent if w.date_added >= today_start)
            by_status = uow.reviews.count_by_status()
            due_now = uow.reviews.count_due(as_of=now)
            reviews_week = uow.reviews.count_reviewed_since(week_ago)

        return DashboardStats(
            total_words=total,
            words_added_today=added_today,
            mastered=by_status.get(LearningStatus.MASTERED, 0),
            need_review=due_now,
            learning=by_status.get(LearningStatus.LEARNING, 0),
            new=by_status.get(LearningStatus.NEW, 0),
            reviews_last_7_days=reviews_week,
        )

    def get_daily_review_counts(self, days: int = 30) -> dict[dt.date, int]:
        with self._uow_factory() as uow:
            return uow.reviews.daily_review_counts(days=days)
