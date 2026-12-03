"""Company-plan dates.

A plan finishes in `duration_days`. One revision lands on the last day.
Two revisions land on the midpoint and the last day. The first attempt for
each problem is spread across the days before that first revision.
"""

from __future__ import annotations


def revision_offsets(duration_days: int, revision_count: int) -> list[int]:
    if duration_days < 1:
        raise ValueError("duration_days must be at least 1")
    if revision_count <= 1 or duration_days == 1:
        return [duration_days]
    midpoint = max(1, duration_days // 2)
    if midpoint >= duration_days:
        return [duration_days]
    return [midpoint, duration_days]


def milestone_offsets(index: int, total: int, duration_days: int, revision_count: int) -> list[int]:
    revisions = revision_offsets(duration_days, revision_count)
    span = max(revisions[0] - 1, 0)
    if total <= 1 or span == 0:
        first = 0
    else:
        first = round(index * span / (total - 1))
    points = [first]
    for day in revisions:
        if day > points[-1]:
            points.append(day)
    return points
