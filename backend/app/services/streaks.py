from datetime import date


def current_streak(active_days: set[date], today: date) -> int:
    cursor = today
    if cursor not in active_days:
        cursor = today.fromordinal(today.toordinal() - 1)
        if cursor not in active_days:
            return 0
    streak = 0
    while cursor in active_days:
        streak += 1
        cursor = cursor.fromordinal(cursor.toordinal() - 1)
    return streak


def longest_streak(active_days: set[date]) -> int:
    best = 0
    for day in active_days:
        previous = day.fromordinal(day.toordinal() - 1)
        if previous in active_days:
            continue
        length = 0
        cursor = day
        while cursor in active_days:
            length += 1
            cursor = cursor.fromordinal(cursor.toordinal() + 1)
        best = max(best, length)
    return best
