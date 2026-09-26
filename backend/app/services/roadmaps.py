from uuid import UUID

from sqlmodel import Session, col, select

from app.models import Company, Question, QuestionCompany, ReviewState, RoadmapItem, User
from app.schemas import RoadmapItemRead, RoadmapQuestion, RoadmapRead
from app.services.errors import AppError
from app.services.questions import _is_due


def get_owned_company(session: Session, user_id: UUID, company_id: UUID) -> Company:
    company = session.get(Company, company_id)
    if company is None or company.user_id != user_id:
        raise AppError("Company not found.", status_code=404)
    return company


def get_roadmap(session: Session, user: User, company_id: UUID) -> RoadmapRead:
    company = get_owned_company(session, user.id, company_id)
    rows = session.exec(
        select(RoadmapItem, Question, ReviewState)
        .join(Question, Question.id == RoadmapItem.question_id)
        .join(ReviewState, ReviewState.question_id == Question.id, isouter=True)
        .where(RoadmapItem.company_id == company.id)
        .order_by(col(RoadmapItem.position))
    ).all()
    items: list[RoadmapItemRead] = []
    for item, question, state in rows:
        due_at = state.due_at if state else None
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
                ),
            )
        )
    return RoadmapRead(company_id=company.id, items=items)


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
    existing = session.exec(select(RoadmapItem).where(RoadmapItem.company_id == company.id)).all()
    for item in existing:
        session.delete(item)
    session.flush()
    for position, question_id in enumerate(question_ids):
        session.add(RoadmapItem(company_id=company.id, question_id=question_id, position=position))
        link = session.get(QuestionCompany, (question_id, company.id))
        if link is None:
            session.add(QuestionCompany(question_id=question_id, company_id=company.id))
    session.commit()
    return get_roadmap(session, user, company.id)
