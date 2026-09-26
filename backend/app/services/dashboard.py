from datetime import date, timedelta

from sqlmodel import Session, col, func, select

from app.models import Question, QuestionTag, ReviewLog, ReviewState, Tag, User
from app.schemas import DashboardSummary, HeatCell, TagMastery
from app.services.questions import due_questions
from app.services.streaks import current_streak, longest_streak
from app.services.time import local_date, user_zone
from datetime import datetime, timezone


def summary(session: Session, user: User) -> DashboardSummary:
    solved = session.exec(
        select(func.count())
        .select_from(ReviewState)
        .join(Question, Question.id == ReviewState.question_id)
        .where(Question.user_id == user.id)
        .where(ReviewState.last_reviewed_at.is_not(None))
    ).one()
    days = _active_days(session, user)
    today = local_date(datetime.now(timezone.utc), user_zone(user))
    return DashboardSummary(
        solved_count=int(solved),
        due_today=len(due_questions(session, user)),
        current_streak=current_streak(days, today),
        longest_streak=longest_streak(days),
    )


def heatmap(session: Session, user: User, start: date | None, end: date | None) -> list[HeatCell]:
    zone = user_zone(user)
    today = local_date(datetime.now(timezone.utc), zone)
    range_end = end or today
    range_start = start or (range_end - timedelta(days=181))
    if range_start > range_end:
        range_start, range_end = range_end, range_start
    counts: dict[date, int] = {}
    logs = session.exec(select(ReviewLog).where(ReviewLog.user_id == user.id)).all()
    for log in logs:
        day = local_date(log.reviewed_at, zone)
        if range_start <= day <= range_end:
            counts[day] = counts.get(day, 0) + 1
    cells: list[HeatCell] = []
    cursor = range_start
    while cursor <= range_end:
        cells.append(HeatCell(date=cursor, count=counts.get(cursor, 0)))
        cursor += timedelta(days=1)
    return cells


def tag_mastery(session: Session, user: User) -> list[TagMastery]:
    tags = session.exec(select(Tag).where(Tag.user_id == user.id).order_by(col(Tag.name))).all()
    rows = session.exec(
        select(QuestionTag.tag_id, ReviewState.repetitions)
        .join(Question, Question.id == QuestionTag.question_id)
        .join(ReviewState, ReviewState.question_id == Question.id, isouter=True)
        .where(Question.user_id == user.id)
    ).all()
    by_tag: dict = {}
    for tag_id, repetitions in rows:
        total, mastered = by_tag.get(tag_id, (0, 0))
        total += 1
        if repetitions is not None and repetitions >= 3:
            mastered += 1
        by_tag[tag_id] = (total, mastered)
    result: list[TagMastery] = []
    for tag in tags:
        total, mastered = by_tag.get(tag.id, (0, 0))
        learning = total - mastered
        score = (mastered / total) if total else 0.0
        result.append(
            TagMastery(
                tag_id=tag.id,
                name=tag.name,
                total=total,
                learning=learning,
                mastered=mastered,
                score=score,
            )
        )
    return result


def _active_days(session: Session, user: User) -> set[date]:
    zone = user_zone(user)
    logs = session.exec(select(ReviewLog.reviewed_at).where(ReviewLog.user_id == user.id)).all()
    return {local_date(reviewed_at, zone) for reviewed_at in logs}
