import html
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

import resend
from sqlmodel import Session, select

from app.core.config import get_settings
from app.models import DigestLog, ReviewLog, User
from app.services.questions import due_questions, serialize_questions
from app.services.time import user_zone

logger = logging.getLogger(__name__)

Sender = Callable[[str, str, str], None]


@dataclass
class DigestRun:
    sent: int = 0
    skipped: int = 0


def send_email(to: str, subject: str, html_body: str) -> None:
    settings = get_settings()
    if not settings.resend_api_key:
        raise RuntimeError("RESEND_API_KEY is not set")
    resend.api_key = settings.resend_api_key
    resend.Emails.send(
        {
            "from": settings.resend_from,
            "to": [to],
            "subject": subject,
            "html": html_body,
        }
    )


def run_daily_digest(
    session: Session,
    now: datetime | None = None,
    sender: Sender = send_email,
    *,
    force: bool = False,
) -> DigestRun:
    moment = now or datetime.now(timezone.utc)
    result = DigestRun()
    users = session.exec(select(User)).all()
    for user in users:
        if user.email_verified_at is None:
            result.skipped += 1
            continue
        zone = user_zone(user)
        local = moment.astimezone(zone)
        if not force and local.hour < user.digest_hour:
            result.skipped += 1
            continue
        sent_on = local.date()
        existing = session.exec(
            select(DigestLog).where(DigestLog.user_id == user.id, DigestLog.sent_on == sent_on)
        ).first()
        if existing is not None:
            result.skipped += 1
            continue
        questions = due_questions(session, user, moment)
        if not questions:
            result.skipped += 1
            continue
        reads = serialize_questions(session, user, questions, include_logs=False)
        notes = _latest_notes(session, [question.id for question in questions])
        subject = f"DSA prep: {len(reads)} question{'s' if len(reads) != 1 else ''} due"
        sender(user.email, subject, _render(reads, notes))
        session.add(DigestLog(user_id=user.id, sent_on=sent_on, question_count=len(reads)))
        session.commit()
        result.sent += 1
        logger.info("Sent digest to %s for %s", user.email, sent_on)
    return result


def _latest_notes(session: Session, question_ids: list) -> dict:
    if not question_ids:
        return {}
    from sqlmodel import col

    logs = session.exec(
        select(ReviewLog)
        .where(col(ReviewLog.question_id).in_(question_ids))
        .order_by(col(ReviewLog.reviewed_at).desc())
    ).all()
    notes: dict = {}
    for log in logs:
        if log.question_id not in notes and log.notes:
            notes[log.question_id] = log.notes
    return notes


def _render(questions, notes: dict) -> str:
    settings = get_settings()
    app_url = settings.app_url.rstrip("/")
    items = []
    for question in questions:
        note = html.escape(notes.get(question.id) or "No notes yet.")
        title = html.escape(question.title)
        leetcode = html.escape(question.url, quote=True)
        app_link = html.escape(f"{app_url}/questions/{question.id}", quote=True)
        items.append(
            "<li>"
            f"<a href=\"{leetcode}\">{title}</a>"
            f" · <a href=\"{app_link}\">Log re-attempt</a>"
            f"<p>{note}</p>"
            "</li>"
        )
    return (
        "<p>These questions are due for review today.</p>"
        f"<ul>{''.join(items)}</ul>"
    )
