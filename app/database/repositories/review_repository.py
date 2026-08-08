"""
Review repository — persistence for spaced-repetition state and history.

Scheduling *math* (SM-2) intentionally does not live here; see
`app/services/srs/scheduler.py`. This repository only reads/writes rows.
"""

from __future__ import annotations

import datetime as dt
from typing import Sequence

from sqlalchemy import func, select

from app.core.constants import LearningStatus
from app.database.models.review import ReviewLog, ReviewState
from app.database.repositories.base import BaseRepository


class ReviewRepository(BaseRepository[ReviewState]):
    model = ReviewState

    def get_by_word_id(self, word_id: int) -> ReviewState | None:
        stmt = select(ReviewState).where(ReviewState.word_id == word_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_or_create(self, word_id: int) -> ReviewState:
        existing = self.get_by_word_id(word_id)
        if existing:
            return existing
        return self.add(ReviewState(word_id=word_id))

    def add_log(self, log: ReviewLog) -> ReviewLog:
        self.session.add(log)
        self.session.flush()
        return log

    def count_due(self, *, as_of: dt.datetime | None = None) -> int:
        as_of = as_of or dt.datetime.utcnow()
        stmt = select(func.count()).select_from(ReviewState).where(ReviewState.due_at <= as_of)
        return self.session.execute(stmt).scalar_one()

    def count_by_status(self) -> dict[LearningStatus, int]:
        stmt = select(ReviewState.status, func.count()).group_by(ReviewState.status)
        rows = self.session.execute(stmt).all()
        counts = {status: 0 for status in LearningStatus}
        for status, count in rows:
            counts[status] = count
        return counts

    def count_reviewed_since(self, since: dt.datetime) -> int:
        stmt = select(func.count()).select_from(ReviewLog).where(ReviewLog.reviewed_at >= since)
        return self.session.execute(stmt).scalar_one()

    def logs_for_word(self, word_id: int) -> Sequence[ReviewLog]:
        stmt = (
            select(ReviewLog)
            .where(ReviewLog.word_id == word_id)
            .order_by(ReviewLog.reviewed_at.desc())
        )
        return self.session.execute(stmt).scalars().all()

    def daily_review_counts(self, *, days: int = 30) -> dict[dt.date, int]:
        """Reviews-per-day for the last `days` days, used by progress charts."""
        since = dt.datetime.utcnow() - dt.timedelta(days=days)
        stmt = select(ReviewLog.reviewed_at).where(ReviewLog.reviewed_at >= since)
        rows = self.session.execute(stmt).scalars().all()
        counts: dict[dt.date, int] = {}
        for reviewed_at in rows:
            day = reviewed_at.date()
            counts[day] = counts.get(day, 0) + 1
        return counts
