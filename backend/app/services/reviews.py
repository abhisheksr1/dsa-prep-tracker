from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Session

from app.models import ReviewLog, ReviewState, User
from app.schemas import ReviewLogRead, ReviewResult, ReviewStateRead
from app.services.questions import get_owned_question
from app.services.roadmaps import advance_plan_review
from app.srs.algorithm import INITIAL_EASE, CardState, Rating, schedule_review


def record_review(
    session: Session,
    user: User,
    question_id: UUID,
    rating: Rating,
    notes: str | None,
    now: datetime | None = None,
) -> ReviewResult:
    question = get_owned_question(session, user.id, question_id)
    reviewed_at = now or datetime.now(timezone.utc)
    state = session.get(ReviewState, question.id)
    if state is None:
        state = ReviewState(
            question_id=question.id,
            ease=INITIAL_EASE,
            interval_days=0,
            repetitions=0,
            lapses=0,
        )
        session.add(state)
        session.flush()

    before = CardState(
        ease=state.ease,
        interval_days=state.interval_days,
        repetitions=state.repetitions,
        lapses=state.lapses,
    )
    ease_before = state.ease
    interval_before = state.interval_days
    plan = advance_plan_review(session, user, question.id, reviewed_at)
    if plan is None:
        result = schedule_review(before, rating, reviewed_at)
        state.ease = result.ease
        state.interval_days = result.interval_days
        state.repetitions = result.repetitions
        state.lapses = result.lapses
        state.due_at = result.due_at
    else:
        state.due_at, state.interval_days = plan
    state.last_reviewed_at = reviewed_at
    cleaned_notes = notes.strip() if notes else None
    log = ReviewLog(
        question_id=question.id,
        user_id=user.id,
        rating=rating,
        notes=cleaned_notes or None,
        reviewed_at=reviewed_at,
        ease_before=ease_before,
        ease_after=state.ease,
        interval_before=interval_before,
        interval_after=state.interval_days,
        repetitions_after=state.repetitions,
    )
    session.add(state)
    session.add(log)
    session.commit()
    session.refresh(state)
    session.refresh(log)
    return ReviewResult(
        review_state=ReviewStateRead(
            ease=state.ease,
            interval_days=state.interval_days,
            repetitions=state.repetitions,
            lapses=state.lapses,
            due_at=state.due_at,
            last_reviewed_at=state.last_reviewed_at,
        ),
        log=ReviewLogRead(
            id=log.id,
            rating=log.rating,
            notes=log.notes,
            reviewed_at=log.reviewed_at,
            ease_before=log.ease_before,
            ease_after=log.ease_after,
            interval_before=log.interval_before,
            interval_after=log.interval_after,
            repetitions_after=log.repetitions_after,
        ),
    )
