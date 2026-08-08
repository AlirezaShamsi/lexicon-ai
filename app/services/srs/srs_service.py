"""
SRS service — bridges the pure `scheduler` module with persistence.

This is what the Quiz/Review UI calls after the user taps Again/Hard/
Good/Easy: it updates `ReviewState`, appends a `ReviewLog` row, and
returns the result so the UI can show "next review in 6 days" feedback.
"""

from __future__ import annotations

import datetime as dt

from app.core.constants import ReviewGrade
from app.database.models.review import ReviewLog
from app.database.unit_of_work import UnitOfWorkFactory
from app.services.srs.scheduler import SchedulingInput, SchedulingResult, schedule_next_review


class SrsService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def get_due_words(self, *, limit: int | None = None):
        with self._uow_factory() as uow:
            return uow.words.list_due_for_review(limit=limit)

    def count_due(self) -> int:
        with self._uow_factory() as uow:
            return uow.reviews.count_due()

    def submit_review(self, word_id: int, grade: ReviewGrade) -> SchedulingResult:
        """Record a review and advance the word's SM-2 state."""
        with self._uow_factory() as uow:
            state = uow.reviews.get_or_create(word_id)
            result = schedule_next_review(
                SchedulingInput(
                    ease_factor=state.ease_factor,
                    interval_days=state.interval_days,
                    repetitions=state.repetitions,
                ),
                grade,
            )

            previous_interval = state.interval_days
            state.ease_factor = result.ease_factor
            state.interval_days = result.interval_days
            state.repetitions = result.repetitions
            state.status = result.status
            state.due_at = result.due_at
            state.last_reviewed_at = dt.datetime.utcnow()

            uow.reviews.add_log(
                ReviewLog(
                    word_id=word_id,
                    grade=grade,
                    previous_interval_days=previous_interval,
                    new_interval_days=result.interval_days,
                )
            )
            return result
