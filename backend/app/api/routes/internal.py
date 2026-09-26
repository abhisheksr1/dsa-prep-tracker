import secrets

from fastapi import APIRouter, Depends, Header
from sqlmodel import Session

from app.core.config import get_settings
from app.core.database import get_session
from app.schemas import DigestRunRead
from app.services.digest import run_daily_digest, send_email
from app.services.errors import AppError

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/review-scan", response_model=DigestRunRead)
def review_scan(
    force: bool = False,
    x_cron_secret: str = Header(default=""),
    session: Session = Depends(get_session),
) -> DigestRunRead:
    settings = get_settings()
    if not settings.cron_secret or not secrets.compare_digest(x_cron_secret, settings.cron_secret):
        raise AppError("Invalid cron secret.", status_code=401)
    result = run_daily_digest(session, sender=send_email, force=force)
    return DigestRunRead(sent=result.sent, skipped=result.skipped)
