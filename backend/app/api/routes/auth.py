from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.core.security import create_access_token
from app.models import User
from app.schemas import LoginRequest, PasswordChange, TokenResponse, UserCreate, UserRead
from app.services.accounts import authenticate, change_password, register_user
from app.services.rate_limit import enforce_login_limit, enforce_password_change_limit, enforce_signup_limit

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_read(user: User) -> UserRead:
    return UserRead(id=user.id, email=user.email, timezone=user.timezone, digest_hour=user.digest_hour)


@router.post("/register", response_model=UserRead, status_code=201)
def register(body: UserCreate, request: Request, session: Session = Depends(get_session)) -> UserRead:
    enforce_signup_limit(request)
    return _user_read(register_user(session, body.email, body.password))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, session: Session = Depends(get_session)) -> TokenResponse:
    enforce_login_limit(request, body.email)
    user = authenticate(session, body.email, body.password)
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> UserRead:
    return _user_read(user)


@router.post("/password", status_code=204)
def update_password(
    body: PasswordChange,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    enforce_password_change_limit(str(user.id))
    change_password(session, user, body.current_password, body.new_password)
