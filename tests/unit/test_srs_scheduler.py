"""Unit tests for the pure SM-2 scheduling function."""

from __future__ import annotations

import datetime as dt

from app.core.constants import LearningStatus, ReviewGrade
from app.services.srs.scheduler import SchedulingInput, schedule_next_review


def test_first_good_review_sets_interval_to_one_day():
    result = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=0, repetitions=0), ReviewGrade.GOOD
    )
    assert result.repetitions == 1
    assert result.interval_days == 1
    assert result.status == LearningStatus.REVIEWING


def test_second_good_review_sets_interval_to_six_days():
    result = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=1, repetitions=1), ReviewGrade.GOOD
    )
    assert result.repetitions == 2
    assert result.interval_days == 6


def test_third_review_multiplies_by_ease_factor():
    result = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=6, repetitions=2), ReviewGrade.GOOD
    )
    assert result.repetitions == 3
    assert result.interval_days == round(6 * result.ease_factor)


def test_again_resets_repetitions_and_requeues_soon():
    result = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=6, repetitions=3), ReviewGrade.AGAIN
    )
    assert result.repetitions == 0
    assert result.interval_days == 0
    assert result.status == LearningStatus.LEARNING
    assert result.due_at < dt.datetime.utcnow() + dt.timedelta(minutes=15)


def test_ease_factor_never_drops_below_minimum():
    state = SchedulingInput(ease_factor=1.31, interval_days=10, repetitions=5)
    result = schedule_next_review(state, ReviewGrade.AGAIN)
    assert result.ease_factor >= 1.3


def test_easy_grade_increases_ease_factor_more_than_good():
    good = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=6, repetitions=2), ReviewGrade.GOOD
    )
    easy = schedule_next_review(
        SchedulingInput(ease_factor=2.5, interval_days=6, repetitions=2), ReviewGrade.EASY
    )
    assert easy.ease_factor > good.ease_factor


def test_long_interval_marks_word_mastered():
    result = schedule_next_review(
        SchedulingInput(ease_factor=2.6, interval_days=15, repetitions=3), ReviewGrade.EASY
    )
    assert result.interval_days >= 21
    assert result.status == LearningStatus.MASTERED
