import logging
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlmodel import Session

from app.core.database import get_engine
from app.services.digest import run_daily_digest

logger = logging.getLogger(__name__)


def _scan() -> None:
    try:
        with Session(get_engine()) as session:
            result = run_daily_digest(session, datetime.now(timezone.utc), force=False)
        logger.info("Review scan finished: sent=%s skipped=%s", result.sent, result.skipped)
    except Exception:
        logger.exception("Review scan failed")


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(_scan, "cron", hour="*/6", minute=0, id="review-scan", replace_existing=True)
    scheduler.start()
    return scheduler


def shutdown_scheduler(scheduler: BackgroundScheduler) -> None:
    scheduler.shutdown(wait=False)
