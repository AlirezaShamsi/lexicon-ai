"""
SM-2 spaced-repetition scheduling algorithm.

Pure functions with no database/UI dependency, so scheduling math can be
unit-tested in complete isolation from persistence.

The classic SM-2 quality scale (0-5) is mapped from the four-button
Anki-style UX (`ReviewGrade`) as follows:

    AGAIN -> 0   (complete blackout / forgot)
    HARD  -> 3   (recalled with serious difficulty)
    GOOD  -> 4   (recalled with some hesitation)
    EASY  -> 5   (perfect, effortless recall)

Reference: Piotr Wozniak's SuperMemo SM-2 algorithm.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.core.constants import LearningStatus, ReviewGrade

_GRADE_TO_QUALITY = {
    ReviewGrade.AGAIN: 0,
    ReviewGrade.HARD: 3,
    ReviewGrade.GOOD: 4,
    ReviewGrade.EASY: 5,
}

_MIN_EASE_FACTOR = 1.3


@dataclass(slots=True)
class SchedulingInput:
    ease_factor: float
    interval_days: int
    repetitions: int


@dataclass(slots=True)
class SchedulingResult:
    ease_factor: float
    interval_days: int
    repetitions: int
    status: LearningStatus
    due_at: dt.datetime


def schedule_next_review(
    current: SchedulingInput,
    grade: ReviewGrade,
    *,
    now: dt.datetime | None = None,
) -> SchedulingResult:
    """Compute the next ease factor, interval, and due date via SM-2.

    On a failed recall (`AGAIN`), repetitions reset to 0 and the word is
    shown again the same day (short 10-minute relearning step handled by
    the caller/UI as an immediate requeue), matching standard SM-2
    "lapse" behavior while keeping this function deterministic on dates.
    """
    now = now or dt.datetime.utcnow()
    quality = _GRADE_TO_QUALITY[grade]

    new_ease_factor = current.ease_factor + (
        0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    )
    new_ease_factor = max(new_ease_factor, _MIN_EASE_FACTOR)

    if quality < 3:
        # Lapse: restart the learning steps.
        new_repetitions = 0
        new_interval = 0
        status = LearningStatus.LEARNING
        due_at = now + dt.timedelta(minutes=10)
    else:
        new_repetitions = current.repetitions + 1
        if new_repetitions == 1:
            new_interval = 1
        elif new_repetitions == 2:
            new_interval = 6
        else:
            new_interval = round(current.interval_days * new_ease_factor)
        new_interval = max(new_interval, 1)
        due_at = now + dt.timedelta(days=new_interval)
        status = LearningStatus.MASTERED if new_interval >= 21 else LearningStatus.REVIEWING

    return SchedulingResult(
        ease_factor=round(new_ease_factor, 3),
        interval_days=new_interval,
        repetitions=new_repetitions,
        status=status,
        due_at=due_at,
    )
