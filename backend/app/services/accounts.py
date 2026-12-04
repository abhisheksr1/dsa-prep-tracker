import re
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.security import hash_password, verify_password
from app.models import User
from app.services.errors import AppError

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not _EMAIL.match(cleaned):
        raise AppError("Enter a valid email address.", status_code=422)
    return cleaned


def register_user(session: Session, email: str, password: str) -> User:
    user = User(email=normalize_email(email), password_hash=hash_password(password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError("An account with that email already exists.", status_code=409) from exc
    session.refresh(user)
    return user


def authenticate(session: Session, email: str, password: str) -> User:
    cleaned = normalize_email(email)
    user = session.exec(select(User).where(User.email == cleaned)).first()
    if user is None or not verify_password(password, user.password_hash):
        raise AppError("Incorrect email or password.", status_code=401)
    return user


def change_password(session: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AppError("Current password is incorrect.", status_code=401)
    if current_password == new_password:
        raise AppError("Choose a different password.", status_code=422)
    user.password_hash = hash_password(new_password)
    session.add(user)
    session.commit()


def require_owned_ids(found: list, requested: list[UUID], label: str) -> None:
    if len(found) != len(set(requested)):
        raise AppError(f"Unknown {label}.", status_code=422)
