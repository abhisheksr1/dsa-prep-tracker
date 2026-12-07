from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Session, col, select

from app.models import (
    Company,
    Difficulty,
    Question,
    QuestionCompany,
    QuestionTag,
    ReviewLog,
    ReviewState,
    Tag,
)
from app.schemas import (
    CompanyRead,
    QuestionRead,
    ReviewLogRead,
    ReviewStateRead,
    TagRead,
)
from app.services.accounts import require_owned_ids
from app.services.errors import AppError
from app.services.time import as_utc, end_of_local_day
from app.models import User


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def validate_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned.startswith(("http://", "https://")):
        raise AppError("URL must start with http:// or https://", status_code=422)
    return cleaned


def get_owned_question(session: Session, user_id: UUID, question_id: UUID) -> Question:
    question = session.get(Question, question_id)
    if question is None or question.user_id != user_id:
        raise AppError("Question not found.", status_code=404)
    return question


def _replace_tags(session: Session, question_id: UUID, user_id: UUID, tag_ids: list[UUID]) -> None:
    tags = []
    if tag_ids:
        tags = list(session.exec(select(Tag).where(Tag.user_id == user_id, col(Tag.id).in_(tag_ids))).all())
        require_owned_ids(tags, tag_ids, "tag")
    existing = session.exec(select(QuestionTag).where(QuestionTag.question_id == question_id)).all()
    for row in existing:
        session.delete(row)
    session.flush()
    for tag in tags:
        session.add(QuestionTag(question_id=question_id, tag_id=tag.id))


def _replace_companies(session: Session, question_id: UUID, user_id: UUID, company_ids: list[UUID]) -> None:
    companies = []
    if company_ids:
        companies = list(
            session.exec(select(Company).where(Company.user_id == user_id, col(Company.id).in_(company_ids))).all()
        )
        require_owned_ids(companies, company_ids, "company")
    existing = session.exec(select(QuestionCompany).where(QuestionCompany.question_id == question_id)).all()
    for row in existing:
        session.delete(row)
    session.flush()
    for company in companies:
        session.add(QuestionCompany(question_id=question_id, company_id=company.id))


def create_question(
    session: Session,
    user: User,
    *,
    title: str,
    url: str,
    difficulty: Difficulty,
    notes: str | None,
    tag_ids: list[UUID],
    company_ids: list[UUID],
) -> Question:
    question = Question(
        user_id=user.id,
        title=title.strip(),
        url=validate_url(url),
        difficulty=difficulty,
        notes=_blank_to_none(notes),
    )
    session.add(question)
    session.flush()
    _replace_tags(session, question.id, user.id, tag_ids)
    _replace_companies(session, question.id, user.id, company_ids)
    session.commit()
    session.refresh(question)
    return question


def update_question(
    session: Session,
    user: User,
    question_id: UUID,
    *,
    title: str | None,
    url: str | None,
    difficulty: Difficulty | None,
    notes: str | None,
    notes_set: bool,
    tag_ids: list[UUID] | None,
    company_ids: list[UUID] | None,
) -> Question:
    question = get_owned_question(session, user.id, question_id)
    if title is not None:
        question.title = title.strip()
    if url is not None:
        question.url = validate_url(url)
    if difficulty is not None:
        question.difficulty = difficulty
    if notes_set:
        question.notes = _blank_to_none(notes)
    question.updated_at = datetime.now(timezone.utc)
    if tag_ids is not None:
        _replace_tags(session, question.id, user.id, tag_ids)
    if company_ids is not None:
        _replace_companies(session, question.id, user.id, company_ids)
    session.add(question)
    session.commit()
    session.refresh(question)
    return question


def delete_question(session: Session, user: User, question_id: UUID) -> None:
    question = get_owned_question(session, user.id, question_id)
    session.delete(question)
    session.commit()


def _require_every(statement, question_column, value_column, ids: list[UUID] | None):
    if not ids:
        return statement
    for item_id in dict.fromkeys(ids):
        statement = statement.where(
            select(question_column)
            .where(question_column == Question.id, value_column == item_id)
            .exists()
        )
    return statement


def list_questions(
    session: Session,
    user: User,
    *,
    q: str | None,
    difficulty: Difficulty | None,
    tag_ids: list[UUID] | None,
    company_ids: list[UUID] | None,
    due: bool,
) -> list[Question]:
    statement = select(Question).where(Question.user_id == user.id)
    if q:
        statement = statement.where(col(Question.title).ilike(f"%{q.strip()}%"))
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)
    statement = _require_every(
        statement, QuestionTag.question_id, QuestionTag.tag_id, tag_ids
    )
    statement = _require_every(
        statement, QuestionCompany.question_id, QuestionCompany.company_id, company_ids
    )
    if due:
        statement = statement.join(ReviewState, ReviewState.question_id == Question.id).where(
            ReviewState.due_at <= end_of_local_day(user)
        )
    statement = statement.order_by(col(Question.created_at).desc())
    return list(session.exec(statement).all())


def due_questions(session: Session, user: User, now: datetime | None = None) -> list[Question]:
    end = end_of_local_day(user, now)
    statement = (
        select(Question)
        .join(ReviewState, ReviewState.question_id == Question.id)
        .where(Question.user_id == user.id)
        .where(ReviewState.due_at.is_not(None))
        .where(ReviewState.due_at <= end)
        .order_by(col(ReviewState.due_at))
    )
    return list(session.exec(statement).all())


def _is_due(state: ReviewState | None, user: User) -> bool:
    if state is None or state.due_at is None:
        return False
    return as_utc(state.due_at) <= as_utc(end_of_local_day(user))


def serialize_questions(
    session: Session,
    user: User,
    questions: list[Question],
    *,
    include_logs: bool,
) -> list[QuestionRead]:
    if not questions:
        return []
    ids = [question.id for question in questions]
    tag_rows = session.exec(
        select(QuestionTag.question_id, Tag)
        .join(Tag, Tag.id == QuestionTag.tag_id)
        .where(col(QuestionTag.question_id).in_(ids))
    ).all()
    company_rows = session.exec(
        select(QuestionCompany.question_id, Company)
        .join(Company, Company.id == QuestionCompany.company_id)
        .where(col(QuestionCompany.question_id).in_(ids))
    ).all()
    states = {
        state.question_id: state
        for state in session.exec(select(ReviewState).where(col(ReviewState.question_id).in_(ids))).all()
    }
    tags_by_question: dict[UUID, list[TagRead]] = {question_id: [] for question_id in ids}
    for question_id, tag in tag_rows:
        tags_by_question[question_id].append(TagRead(id=tag.id, name=tag.name))
    companies_by_question: dict[UUID, list[CompanyRead]] = {question_id: [] for question_id in ids}
    for question_id, company in company_rows:
        companies_by_question[question_id].append(CompanyRead(id=company.id, name=company.name))

    logs_by_question: dict[UUID, list[ReviewLogRead]] = {question_id: [] for question_id in ids}
    if include_logs:
        logs = session.exec(
            select(ReviewLog)
            .where(col(ReviewLog.question_id).in_(ids))
            .order_by(col(ReviewLog.reviewed_at).desc())
        ).all()
        for log in logs:
            bucket = logs_by_question[log.question_id]
            if len(bucket) < 20:
                bucket.append(_log_read(log))

    reads: list[QuestionRead] = []
    for question in questions:
        state = states.get(question.id)
        reads.append(
            QuestionRead(
                id=question.id,
                title=question.title,
                url=question.url,
                difficulty=question.difficulty,
                notes=question.notes,
                created_at=question.created_at,
                updated_at=question.updated_at,
                tags=sorted(tags_by_question[question.id], key=lambda item: item.name.lower()),
                companies=sorted(companies_by_question[question.id], key=lambda item: item.name.lower()),
                review_state=_state_read(state) if state else None,
                is_due=_is_due(state, user),
                recent_logs=logs_by_question[question.id],
            )
        )
    return reads


def _state_read(state: ReviewState) -> ReviewStateRead:
    return ReviewStateRead(
        ease=state.ease,
        interval_days=state.interval_days,
        repetitions=state.repetitions,
        lapses=state.lapses,
        due_at=state.due_at,
        last_reviewed_at=state.last_reviewed_at,
    )


def _log_read(log: ReviewLog) -> ReviewLogRead:
    return ReviewLogRead(
        id=log.id,
        rating=log.rating,
        notes=log.notes,
        reviewed_at=log.reviewed_at,
        ease_before=log.ease_before,
        ease_after=log.ease_after,
        interval_before=log.interval_before,
        interval_after=log.interval_after,
        repetitions_after=log.repetitions_after,
    )
