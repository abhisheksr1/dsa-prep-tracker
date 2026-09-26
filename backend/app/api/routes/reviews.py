from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import User
from app.schemas import QuestionRead
from app.services.questions import due_questions, serialize_questions

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("/due", response_model=list[QuestionRead])
def get_due(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[QuestionRead]:
    questions = due_questions(session, user)
    return serialize_questions(session, user, questions, include_logs=True)
