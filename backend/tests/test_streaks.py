from datetime import date

from app.services.streaks import current_streak, longest_streak


def test_current_streak_counts_through_today():
    today = date(2026, 9, 26)
    days = {today, date(2026, 9, 25), date(2026, 9, 24)}
    assert current_streak(days, today) == 3


def test_current_streak_allows_yesterday_if_today_is_empty():
    today = date(2026, 9, 26)
    days = {date(2026, 9, 25), date(2026, 9, 24)}
    assert current_streak(days, today) == 2


def test_current_streak_breaks_on_a_gap():
    today = date(2026, 9, 26)
    days = {today, date(2026, 9, 24)}
    assert current_streak(days, today) == 1


def test_longest_streak_finds_the_best_run():
    days = {
        date(2026, 9, 1),
        date(2026, 9, 2),
        date(2026, 9, 10),
        date(2026, 9, 11),
        date(2026, 9, 12),
        date(2026, 9, 13),
    }
    assert longest_streak(days) == 4
    assert longest_streak(set()) == 0
