from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.core.security import create_access_token
from app.models import User
from app.schemas import (
    LoginRequest,
    PasswordChange,
    ResendVerificationRequest,
    StatusMessage,
    TokenResponse,
    UserCreate,
    UserRead,
    VerifyEmailRequest,
)
from app.services.accounts import authenticate, change_password, register_user
from app.services.rate_limit import (
    enforce_login_limit,
    enforce_password_change_limit,
    enforce_resend_limit,
    enforce_signup_limit,
)
from app.services.verification import CHECK_EMAIL, EMAIL_CONFIRMED, RESEND_MESSAGE, resend_verification, verify_email_token

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_read(user: User) -> UserRead:
    return UserRead(id=user.id, email=user.email, timezone=user.timezone, digest_hour=user.digest_hour)


@router.post("/register", response_model=StatusMessage, status_code=201)
def register(body: UserCreate, request: Request, session: Session = Depends(get_session)) -> StatusMessage:
    enforce_signup_limit(request)
    register_user(session, body.email, body.password)
    return StatusMessage(detail=CHECK_EMAIL)


@router.post("/verify-email", response_model=StatusMessage)
def verify_email(body: VerifyEmailRequest, session: Session = Depends(get_session)) -> StatusMessage:
    verify_email_token(session, body.token)
    return StatusMessage(detail=EMAIL_CONFIRMED)


@router.post("/resend-verification", response_model=StatusMessage, status_code=202)
def resend_verification_email(
    body: ResendVerificationRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> StatusMessage:
    enforce_resend_limit(request, body.email)
    resend_verification(session, body.email)
    return StatusMessage(detail=RESEND_MESSAGE)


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
