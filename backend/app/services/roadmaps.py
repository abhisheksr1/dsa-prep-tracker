from datetime import date, datetime
from uuid import UUID

from sqlmodel import Session, col, select

from app.models import Company, Question, QuestionCompany, ReviewState, RoadmapItem, User
from app.schemas import (
    RoadmapImportResult,
    RoadmapItemRead,
    RoadmapQuestion,
    RoadmapRead,
    RoadmapScheduleRead,
)
from app.services.errors import AppError
from app.services.imports import questions_from_csv
from app.services.questions import _is_due
from app.services.time import local_date, shift_days, start_of_local_day, user_zone
from app.srs.plan import milestone_offsets, revision_offsets


def get_owned_company(session: Session, user_id: UUID, company_id: UUID) -> Company:
    company = session.get(Company, company_id)
    if company is None or company.user_id != user_id:
        raise AppError("Company not found.", status_code=404)
    return company


def _schedule_read(company: Company) -> RoadmapScheduleRead:
    duration = company.plan_duration_days
    started = company.plan_started_on
    days = revision_offsets(duration, company.revision_count) if duration and started else []
    ends = shift_days(started, duration) if duration and started else None
    return RoadmapScheduleRead(
        started_on=started,
        duration_days=duration,
        revision_count=company.revision_count,
        revision_days=days,
        ends_on=ends,
    )


def _step_name(checkpoints_done: int, milestone_count: int) -> str | None:
    if checkpoints_done >= milestone_count:
        return None
    if checkpoints_done == 0:
        return "First attempt"
    return "Revision"


def get_roadmap(session: Session, user: User, company_id: UUID) -> RoadmapRead:
    company = get_owned_company(session, user.id, company_id)
    rows = session.exec(
        select(RoadmapItem, Question, ReviewState)
        .join(Question, Question.id == RoadmapItem.question_id)
        .join(ReviewState, ReviewState.question_id == Question.id, isouter=True)
        .where(RoadmapItem.company_id == company.id)
        .order_by(col(RoadmapItem.position))
    ).all()
    total = len(rows)
    items: list[RoadmapItemRead] = []
    for index, (item, question, state) in enumerate(rows):
        due_at = state.due_at if state else None
        step = None
        if company.plan_duration_days and company.plan_started_on:
            count = len(milestone_offsets(index, total, company.plan_duration_days, company.revision_count))
            step = _step_name(item.checkpoints_done, count)
        items.append(
            RoadmapItemRead(
                position=item.position,
                question=RoadmapQuestion(
                    id=question.id,
                    title=question.title,
                    url=question.url,
                    difficulty=question.difficulty,
                    due_at=due_at,
                    is_due=_is_due(state, user),
                    step=step,
                ),
            )
        )
    return RoadmapRead(company_id=company.id, schedule=_schedule_read(company), items=items)


def _ordered_items(session: Session, company_id: UUID) -> list[RoadmapItem]:
    return list(
        session.exec(
            select(RoadmapItem).where(RoadmapItem.company_id == company_id).order_by(col(RoadmapItem.position))
        ).all()
    )


def _starting_checkpoint(session: Session, question_id: UUID) -> int:
    state = session.get(ReviewState, question_id)
    if state is not None and state.last_reviewed_at is not None:
        return 1
    return 0


def _due_on(user: User, day: date) -> datetime:
    return start_of_local_day(day, user_zone(user))


def _milestone_days(company: Company, index: int, total: int) -> list[date]:
    if company.plan_started_on is None or company.plan_duration_days is None:
        return []
    offsets = milestone_offsets(index, total, company.plan_duration_days, company.revision_count)
    return [shift_days(company.plan_started_on, offset) for offset in offsets]


def apply_plan_dates(session: Session, user: User, company: Company) -> None:
    items = _ordered_items(session, company.id)
    total = len(items)
    for index, item in enumerate(items):
        days = _milestone_days(company, index, total)
        if not days or item.checkpoints_done >= len(days):
            continue
        state = session.get(ReviewState, item.question_id)
        if state is None:
            state = ReviewState(question_id=item.question_id)
            session.add(state)
        state.due_at = _due_on(user, days[item.checkpoints_done])
        session.add(state)


def _release_unfinished(session: Session, user: User, company: Company) -> None:
    items = _ordered_items(session, company.id)
    total = len(items)
    for index, item in enumerate(items):
        days = _milestone_days(company, index, total)
        if not days or item.checkpoints_done >= len(days):
            continue
        state = session.get(ReviewState, item.question_id)
        if state is not None:
            state.due_at = None
            session.add(state)


def replace_roadmap(session: Session, user: User, company_id: UUID, question_ids: list[UUID]) -> RoadmapRead:
    company = get_owned_company(session, user.id, company_id)
    if len(question_ids) != len(set(question_ids)):
        raise AppError("Roadmap question ids must be unique.", status_code=422)
    if question_ids:
        questions = list(
            session.exec(select(Question).where(Question.user_id == user.id, col(Question.id).in_(question_ids))).all()
        )
        if len(questions) != len(question_ids):
            raise AppError("Unknown question.", status_code=422)
    existing = _ordered_items(session, company.id)
    kept = {item.question_id: item.checkpoints_done for item in existing}
    for item in existing:
        session.delete(item)
    session.flush()
    for position, question_id in enumerate(question_ids):
        session.add(
            RoadmapItem(
                company_id=company.id,
                question_id=question_id,
                position=position,
                checkpoints_done=kept.get(question_id, _starting_checkpoint(session, question_id)),
            )
        )
        link = session.get(QuestionCompany, (question_id, company.id))
        if link is None:
            session.add(QuestionCompany(question_id=question_id, company_id=company.id))
    session.flush()
    if company.plan_duration_days and company.plan_started_on:
        apply_plan_dates(session, user, company)
    session.commit()
    return get_roadmap(session, user, company.id)


def set_schedule(
    session: Session,
    user: User,
    company_id: UUID,
    duration_days: int | None,
    revision_count: int,
    *,
    restart: bool,
    today: date | None = None,
) -> RoadmapRead:
    company = get_owned_company(session, user.id, company_id)
    if duration_days is None:
        if company.plan_duration_days and company.plan_started_on:
            _release_unfinished(session, user, company)
        company.plan_duration_days = None
        company.plan_started_on = None
        session.add(company)
        session.commit()
        return get_roadmap(session, user, company.id)

    start = today or local_date(datetime.now(user_zone(user)), user_zone(user))
    first_time = company.plan_started_on is None or company.plan_duration_days is None
    if first_time or restart:
        company.plan_started_on = start
    company.plan_duration_days = duration_days
    company.revision_count = revision_count
    session.add(company)
    if restart:
        for item in _ordered_items(session, company.id):
            item.checkpoints_done = _starting_checkpoint(session, item.question_id)
            session.add(item)
        session.flush()
    apply_plan_dates(session, user, company)
    session.commit()
    return get_roadmap(session, user, company.id)


def import_csv(session: Session, user: User, company_id: UUID, raw: bytes) -> RoadmapImportResult:
    company = get_owned_company(session, user.id, company_id)
    ordered_ids, created, errors = questions_from_csv(session, user, raw, company)
    current = [item.question_id for item in _ordered_items(session, company.id)]
    seen = set(current)
    added = 0
    skipped = 0
    for question_id in ordered_ids:
        if question_id in seen:
            skipped += 1
            continue
        seen.add(question_id)
        current.append(question_id)
        added += 1
    roadmap = replace_roadmap(session, user, company.id, current)
    return RoadmapImportResult(created=created, added=added, skipped=skipped, errors=errors, roadmap=roadmap)


def advance_plan_review(session: Session, user: User, question_id: UUID, reviewed_at: datetime) -> tuple[datetime | None, int] | None:
    """Move the earliest unfinished plan checkpoint forward.

    Returns (next due, days until it) when a plan owns this review.
    The due is None after the last checkpoint. Returns None when no plan applies.
    """
    rows = session.exec(
        select(RoadmapItem, Company)
        .join(Company, Company.id == RoadmapItem.company_id)
        .where(RoadmapItem.question_id == question_id, Company.user_id == user.id)
        .where(Company.plan_duration_days.is_not(None), Company.plan_started_on.is_not(None))
    ).all()
    if not rows:
        return None
    company_ids = {company.id for _, company in rows}
    ordered = {company_id: _ordered_items(session, company_id) for company_id in company_ids}
    candidates: list[tuple[date, RoadmapItem, list[date]]] = []
    for item, company in rows:
        items = ordered[company.id]
        total = len(items)
        index = next(position for position, current in enumerate(items) if current.id == item.id)
        days = _milestone_days(company, index, total)
        if item.checkpoints_done >= len(days):
            continue
        candidates.append((days[item.checkpoints_done], item, days))
    if not candidates:
        return None
    _, item, days = min(candidates, key=lambda candidate: candidate[0])
    item.checkpoints_done += 1
    session.add(item)
    if item.checkpoints_done >= len(days):
        return None, 0
    nxt = days[item.checkpoints_done]
    zone = user_zone(user)
    gap = max((nxt - local_date(reviewed_at, zone)).days, 0)
    return _due_on(user, nxt), gap
