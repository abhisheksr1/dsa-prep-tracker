from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.core.database import get_session
from app.core.security import decode_access_token
from app.models import User
from app.services.errors import AppError

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: Session = Depends(get_session),
) -> User:
    if credentials is None:
        raise AppError("Not authenticated.", status_code=401)
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError) as exc:
        raise AppError("Invalid token.", status_code=401) from exc
    user = session.get(User, user_id)
    if user is None:
        raise AppError("Invalid token.", status_code=401)
    return user


def parse_uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise AppError("Invalid id.", status_code=422) from exc
