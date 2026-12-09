"""SM-2 style scheduler.

The function is pure: it does not read the clock or the database.
The caller passes `now`. The first review is 3 days for Hard, 7 for Good, and 15 for Easy.
Later Good reviews use a fixed ladder (7, 30 days), then previous interval × ease.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

INITIAL_EASE = 2.5
MIN_EASE = 1.3
LEARNING_STEPS = (1, 7, 30)
FIRST_HARD_DAYS = 3
FIRST_GOOD_DAYS = 7
FIRST_EASY_DAYS = 15
HARD_INTERVAL_FACTOR = 1.2
EASY_BONUS = 1.3


class Rating(str, Enum):
    again = "again"
    hard = "hard"
    good = "good"
    easy = "easy"


@dataclass(frozen=True)
class CardState:
    ease: float = INITIAL_EASE
    interval_days: int = 0
    repetitions: int = 0
    lapses: int = 0


@dataclass(frozen=True)
class ScheduleResult:
    ease: float
    interval_days: int
    repetitions: int
    lapses: int
    due_at: datetime


def _ease_after(ease: float, rating: Rating) -> float:
    if rating == Rating.again:
        ease -= 0.20
    elif rating == Rating.hard:
        ease -= 0.15
    elif rating == Rating.easy:
        ease += 0.15
    return max(MIN_EASE, ease)


def _due(now: datetime, interval_days: int) -> datetime:
    return now + timedelta(days=interval_days)


def schedule_review(state: CardState, rating: Rating, now: datetime) -> ScheduleResult:
    ease = _ease_after(state.ease, rating)

    if rating == Rating.again:
        return ScheduleResult(
            ease=ease,
            interval_days=1,
            repetitions=0,
            lapses=state.lapses + 1,
            due_at=_due(now, 1),
        )

    if state.repetitions < 3:
        return _schedule_learning(state, rating, ease, now)

    previous = max(state.interval_days, 1)
    if rating == Rating.hard:
        interval = max(1, round(previous * HARD_INTERVAL_FACTOR))
        repetitions = state.repetitions
    elif rating == Rating.good:
        interval = max(1, round(previous * ease))
        repetitions = state.repetitions + 1
    else:
        interval = max(1, round(previous * ease * EASY_BONUS))
        repetitions = state.repetitions + 1

    return ScheduleResult(
        ease=ease,
        interval_days=interval,
        repetitions=repetitions,
        lapses=state.lapses,
        due_at=_due(now, interval),
    )


def _schedule_learning(
    state: CardState, rating: Rating, ease: float, now: datetime
) -> ScheduleResult:
    if rating == Rating.hard:
        interval = FIRST_HARD_DAYS if state.repetitions == 0 else LEARNING_STEPS[state.repetitions - 1]
        return ScheduleResult(
            ease=ease,
            interval_days=interval,
            repetitions=state.repetitions,
            lapses=state.lapses,
            due_at=_due(now, interval),
        )

    if rating == Rating.good:
        repetitions = state.repetitions + 1
        interval = FIRST_GOOD_DAYS if state.repetitions == 0 else LEARNING_STEPS[repetitions - 1]
        return ScheduleResult(
            ease=ease,
            interval_days=interval,
            repetitions=repetitions,
            lapses=state.lapses,
            due_at=_due(now, interval),
        )

    if state.repetitions == 0:
        return ScheduleResult(
            ease=ease,
            interval_days=FIRST_EASY_DAYS,
            repetitions=2,
            lapses=state.lapses,
            due_at=_due(now, FIRST_EASY_DAYS),
        )
    if state.repetitions == 1:
        return ScheduleResult(ease=ease, interval_days=30, repetitions=3, lapses=state.lapses, due_at=_due(now, 30))

    interval = max(1, round(30 * ease * EASY_BONUS))
    return ScheduleResult(
        ease=ease,
        interval_days=interval,
        repetitions=3,
        lapses=state.lapses,
        due_at=_due(now, interval),
    )
