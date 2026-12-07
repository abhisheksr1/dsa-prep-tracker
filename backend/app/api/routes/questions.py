from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import Company, Difficulty, ReviewLog, User
from app.schemas import (
    QuestionCreate,
    QuestionImportResult,
    QuestionRead,
    QuestionUpdate,
    ReviewCreate,
    ReviewLogRead,
    ReviewResult,
)
from app.services.errors import AppError
from app.services.imports import import_questions, read_bounded
from app.services.questions import (
    _log_read,
    create_question,
    delete_question,
    get_owned_question,
    list_questions,
    serialize_questions,
    update_question,
)
from app.services.reviews import record_review
from sqlmodel import col, select

router = APIRouter(prefix="/questions", tags=["questions"])


@router.get("", response_model=list[QuestionRead])
def get_questions(
    q: str | None = None,
    difficulty: str | None = None,
    tag: list[UUID] | None = Query(default=None),
    company_id: list[UUID] | None = Query(default=None),
    due: bool = False,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[QuestionRead]:
    try:
        parsed = Difficulty(difficulty) if difficulty else None
    except ValueError as exc:
        raise AppError("Unknown difficulty.", status_code=422) from exc
    questions = list_questions(
        session,
        user,
        q=q,
        difficulty=parsed,
        tag_ids=tag,
        company_ids=company_id,
        due=due,
    )
    return serialize_questions(session, user, questions, include_logs=False)


@router.post("", response_model=QuestionRead, status_code=201)
def post_question(
    body: QuestionCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = create_question(
        session,
        user,
        title=body.title,
        url=body.url,
        difficulty=body.difficulty,
        notes=body.notes,
        tag_ids=body.tag_ids,
        company_ids=body.company_ids,
    )
    return serialize_questions(session, user, [question], include_logs=False)[0]


@router.post("/import", response_model=QuestionImportResult)
def post_question_import(
    file: UploadFile = File(...),
    company_id: UUID | None = Form(None),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> QuestionImportResult:
    company = None
    if company_id is not None:
        company = session.get(Company, company_id)
        if company is None or company.user_id != user.id:
            raise AppError("Company not found.", status_code=404)
    return import_questions(session, user, read_bounded(file.file), company)


@router.get("/{question_id}", response_model=QuestionRead)
def get_question(
    question_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = get_owned_question(session, user.id, question_id)
    return serialize_questions(session, user, [question], include_logs=True)[0]


@router.patch("/{question_id}", response_model=QuestionRead)
def patch_question(
    question_id: UUID,
    body: QuestionUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> QuestionRead:
    question = update_question(
        session,
        user,
        question_id,
        title=body.title,
        url=body.url,
        difficulty=body.difficulty,
        notes=body.notes,
        notes_set="notes" in body.model_fields_set,
        tag_ids=body.tag_ids,
        company_ids=body.company_ids,
    )
    return serialize_questions(session, user, [question], include_logs=True)[0]


@router.delete("/{question_id}", status_code=204)
def remove_question(
    question_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    delete_question(session, user, question_id)
    return Response(status_code=204)


@router.post("/{question_id}/reviews", response_model=ReviewResult)
def post_review(
    question_id: UUID,
    body: ReviewCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ReviewResult:
    return record_review(session, user, question_id, body.rating, body.notes)


@router.get("/{question_id}/reviews", response_model=list[ReviewLogRead])
def get_reviews(
    question_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[ReviewLogRead]:
    get_owned_question(session, user.id, question_id)
    logs = session.exec(
        select(ReviewLog)
        .where(ReviewLog.question_id == question_id)
        .order_by(col(ReviewLog.reviewed_at).desc())
    ).all()
    return [_log_read(log) for log in logs]
