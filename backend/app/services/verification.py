import hashlib
import html
import logging
import secrets
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, col, select

from app.core.config import get_settings
from app.models import EmailToken, User
from app.services.digest import send_email
from app.services.errors import AppError

logger = logging.getLogger(__name__)

CHECK_EMAIL = "Check your email to confirm this address."
RESEND_MESSAGE = "If an unverified account exists for that email, a confirmation link is on the way."
CONFIRM_BEFORE_LOGIN = "Confirm your email before logging in."
INVALID_LINK = "This confirmation link is invalid or has expired."
EMAIL_CONFIRMED = "Email confirmed. You can log in."
TOKEN_TTL = timedelta(hours=24)


def deliver_verification(to: str, url: str) -> None:
    settings = get_settings()
    if not settings.resend_api_key:
        logger.info("Email verification link for %s: %s", to, url)
        return
    safe_url = html.escape(url, quote=True)
    send_email(
        to,
        "Confirm your DSA Prep email",
        (
            "<p>Confirm your email to finish creating your account.</p>"
            f'<p><a href="{safe_url}">Confirm email</a></p>'
        ),
    )


def issue_verification(session: Session, user: User) -> None:
    now = datetime.now(timezone.utc)
    pending = session.exec(
        select(EmailToken).where(EmailToken.user_id == user.id, col(EmailToken.used_at).is_(None))
    ).all()
    for row in pending:
        row.used_at = now
        session.add(row)
    raw = secrets.token_urlsafe(32)
    session.add(
        EmailToken(
            user_id=user.id,
            token_hash=_hash_token(raw),
            expires_at=now + TOKEN_TTL,
        )
    )
    session.commit()
    url = f"{get_settings().app_url.rstrip('/')}/verify-email?token={raw}"
    deliver_verification(user.email, url)


def verify_email_token(session: Session, raw_token: str) -> None:
    now = datetime.now(timezone.utc)
    row = session.exec(select(EmailToken).where(EmailToken.token_hash == _hash_token(raw_token))).first()
    if row is None or row.used_at is not None or _aware(row.expires_at) <= now:
        raise AppError(INVALID_LINK, status_code=400)
    user = session.get(User, row.user_id)
    if user is None:
        raise AppError(INVALID_LINK, status_code=400)
    row.used_at = now
    user.email_verified_at = now
    session.add(row)
    session.add(user)
    session.commit()


def resend_verification(session: Session, email: str) -> None:
    from app.services.accounts import normalize_email

    cleaned = normalize_email(email)
    user = session.exec(select(User).where(User.email == cleaned)).first()
    if user is None or user.email_verified_at is not None:
        return
    issue_verification(session, user)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value
