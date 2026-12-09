from datetime import datetime, timedelta, timezone

import pytest

from app.srs.algorithm import INITIAL_EASE, MIN_EASE, CardState, Rating, schedule_review

NOW = datetime(2026, 9, 26, 8, 0, tzinfo=timezone.utc)


def _state(**kwargs) -> CardState:
    defaults = {"ease": INITIAL_EASE, "interval_days": 0, "repetitions": 0, "lapses": 0}
    defaults.update(kwargs)
    return CardState(**defaults)


@pytest.mark.parametrize(
    ("state", "rating", "repetitions", "interval", "ease", "lapses"),
    [
        (_state(), Rating.good, 1, 7, 2.5, 0),
        (_state(), Rating.hard, 0, 3, 2.35, 0),
        (_state(), Rating.again, 0, 1, 2.3, 1),
        (_state(), Rating.easy, 2, 15, 2.65, 0),
        (_state(repetitions=1, interval_days=1), Rating.good, 2, 7, 2.5, 0),
        (_state(repetitions=1, interval_days=1), Rating.hard, 1, 1, 2.35, 0),
        (_state(repetitions=1, interval_days=1), Rating.easy, 3, 30, 2.65, 0),
        (_state(repetitions=1, interval_days=1, lapses=2), Rating.again, 0, 1, 2.3, 3),
        (_state(repetitions=2, interval_days=7), Rating.good, 3, 30, 2.5, 0),
        (_state(repetitions=2, interval_days=7), Rating.hard, 2, 7, 2.35, 0),
        (_state(repetitions=2, interval_days=7), Rating.easy, 3, 103, 2.65, 0),
        (_state(repetitions=2, interval_days=7), Rating.again, 0, 1, 2.3, 1),
        (_state(repetitions=3, interval_days=30), Rating.good, 4, 75, 2.5, 0),
        (_state(repetitions=3, interval_days=30), Rating.hard, 3, 36, 2.35, 0),
        (_state(repetitions=3, interval_days=30), Rating.easy, 4, 103, 2.65, 0),
        (_state(repetitions=3, interval_days=30, lapses=1), Rating.again, 0, 1, 2.3, 2),
        (_state(repetitions=3, interval_days=30, ease=2.0), Rating.good, 4, 60, 2.0, 0),
        (_state(ease=MIN_EASE), Rating.again, 0, 1, MIN_EASE, 1),
        (_state(ease=MIN_EASE, repetitions=3, interval_days=30), Rating.hard, 3, 36, MIN_EASE, 0),
    ],
)
def test_schedule_matrix(state, rating, repetitions, interval, ease, lapses):
    result = schedule_review(state, rating, NOW)
    assert result.repetitions == repetitions
    assert result.interval_days == interval
    assert result.ease == pytest.approx(ease)
    assert result.lapses == lapses
    assert result.due_at == NOW + timedelta(days=interval)
    assert result.interval_days >= 1


def test_again_cannot_push_ease_below_floor():
    state = _state()
    for _ in range(8):
        result = schedule_review(state, Rating.again, NOW)
        state = CardState(
            ease=result.ease,
            interval_days=result.interval_days,
            repetitions=result.repetitions,
            lapses=result.lapses,
        )
    assert state.ease == pytest.approx(MIN_EASE)
    assert state.lapses == 8
    assert state.repetitions == 0


def test_good_ladder_then_graduated_interval():
    state = _state()
    expected = [7, 7, 30]
    for step in expected:
        result = schedule_review(state, Rating.good, NOW)
        assert result.interval_days == step
        state = CardState(
            ease=result.ease,
            interval_days=result.interval_days,
            repetitions=result.repetitions,
            lapses=result.lapses,
        )
    assert state.repetitions == 3
    graduated = schedule_review(state, Rating.good, NOW)
    assert graduated.interval_days == round(30 * INITIAL_EASE)
    assert graduated.repetitions == 4
