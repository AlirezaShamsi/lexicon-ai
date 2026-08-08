"""
Spaced-repetition models.

`ReviewState` holds exactly one row per word: the live SM-2 parameters
the scheduler reads/writes on every review. `ReviewLog` is an
append-only history table used purely for statistics and charts
(reviews-per-day, retention rate, etc.) and is never mutated after
insert, so it safely accumulates without affecting scheduling logic.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import Float, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import LearningStatus, ReviewGrade
from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.database.models.word import Word


class ReviewState(TimestampMixin, Base):
    """Live SM-2 scheduling state for one word (one-to-one with Word)."""

    __tablename__ = "review_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(
        ForeignKey("words.id", ondelete="CASCADE"), unique=True, index=True
    )

    ease_factor: Mapped[float] = mapped_column(Float, default=2.5)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[LearningStatus] = mapped_column(
        SAEnum(LearningStatus, native_enum=False, length=20), default=LearningStatus.NEW
    )
    due_at: Mapped[dt.datetime] = mapped_column(
        default=lambda: dt.datetime.utcnow()
    )
    last_reviewed_at: Mapped[dt.datetime | None] = mapped_column(default=None)

    word: Mapped["Word"] = relationship(back_populates="review_state")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (
            f"ReviewState(word_id={self.word_id!r}, status={self.status!r}, "
            f"due_at={self.due_at!r})"
        )


class ReviewLog(Base):
    """Append-only record of a single review event, used for analytics."""

    __tablename__ = "review_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"), index=True)

    grade: Mapped[ReviewGrade] = mapped_column(SAEnum(ReviewGrade, native_enum=False, length=10))
    reviewed_at: Mapped[dt.datetime] = mapped_column(
        default=lambda: dt.datetime.utcnow(), index=True
    )
    previous_interval_days: Mapped[int] = mapped_column(Integer)
    new_interval_days: Mapped[int] = mapped_column(Integer)

    word: Mapped["Word"] = relationship(back_populates="review_logs")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ReviewLog(word_id={self.word_id!r}, grade={self.grade!r})"
