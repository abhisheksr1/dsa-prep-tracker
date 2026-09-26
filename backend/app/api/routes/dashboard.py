from datetime import date

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import User
from app.schemas import DashboardSummary, HeatCell, TagMastery
from app.services.dashboard import heatmap, summary, tag_mastery

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_summary(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> DashboardSummary:
    return summary(session, user)


@router.get("/heatmap", response_model=list[HeatCell])
def get_heatmap(
    start: date | None = None,
    end: date | None = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[HeatCell]:
    return heatmap(session, user, start, end)


@router.get("/tags", response_model=list[TagMastery])
def get_tags(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> list[TagMastery]:
    return tag_mastery(session, user)
