import logging
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.database import get_engine
from app.main import app
from app.models import EmailToken, User
from app.services.rate_limit import reset_signup_limits
from app.services.verification import CONFIRM_BEFORE_LOGIN, INVALID_LINK
from tests.conftest import client, verification_token


def test_login_stays_closed_until_the_link_is_opened():
    http = client()
    created = http.post(
        "/api/auth/register",
        json={"email": "pending@example.com", "password": "password123"},
    )
    assert created.status_code == 201
    assert "token" not in created.text
    assert created.json()["detail"] == "Check your email to confirm this address."

    wrong = http.post("/api/auth/login", json={"email": "pending@example.com", "password": "nope-nope"})
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "Incorrect email or password."

    blocked = http.post("/api/auth/login", json={"email": "pending@example.com", "password": "password123"})
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == CONFIRM_BEFORE_LOGIN
    assert "access_token" not in blocked.json()

    verified = http.post("/api/auth/verify-email", json={"token": verification_token("pending@example.com")})
    assert verified.status_code == 200
    assert verified.json()["detail"] == "Email confirmed. You can log in."
    login = http.post("/api/auth/login", json={"email": "pending@example.com", "password": "password123"})
    assert login.status_code == 200


def test_reused_and_unknown_links_are_rejected():
    http = client()
    http.post("/api/auth/register", json={"email": "once@example.com", "password": "password123"})
    token = verification_token("once@example.com")
    assert http.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    again = http.post("/api/auth/verify-email", json={"token": token})
    assert again.status_code == 400
    assert again.json()["detail"] == INVALID_LINK
    unknown = http.post("/api/auth/verify-email", json={"token": "a" * 32})
    assert unknown.status_code == 400
    assert unknown.json()["detail"] == INVALID_LINK


def test_expired_link_is_rejected():
    http = client()
    http.post("/api/auth/register", json={"email": "stale@example.com", "password": "password123"})
    token = verification_token("stale@example.com")
    with Session(get_engine()) as session:
        user = session.exec(select(User).where(User.email == "stale@example.com")).one()
        row = session.exec(select(EmailToken).where(EmailToken.user_id == user.id)).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        session.add(row)
        session.commit()
    expired = http.post("/api/auth/verify-email", json={"token": token})
    assert expired.status_code == 400
    assert expired.json()["detail"] == INVALID_LINK


def test_a_new_signup_invalidates_the_previous_link_and_keeps_the_password():
    http = client()
    first = http.post("/api/auth/register", json={"email": "retry@example.com", "password": "password123"})
    assert first.status_code == 201
    original = verification_token("retry@example.com")
    second = http.post("/api/auth/register", json={"email": "retry@example.com", "password": "other-password"})
    assert second.status_code == 201
    assert second.json() == first.json()
    stale = http.post("/api/auth/verify-email", json={"token": original})
    assert stale.status_code == 400
    fresh = http.post("/api/auth/verify-email", json={"token": verification_token("retry@example.com")})
    assert fresh.status_code == 200
    old_password = http.post("/api/auth/login", json={"email": "retry@example.com", "password": "password123"})
    assert old_password.status_code == 200
    replaced = http.post("/api/auth/login", json={"email": "retry@example.com", "password": "other-password"})
    assert replaced.status_code == 401


def test_resend_does_not_reveal_whether_the_mailbox_exists():
    http = client()
    http.post("/api/auth/register", json={"email": "quiet@example.com", "password": "password123"})
    unknown = http.post("/api/auth/resend-verification", json={"email": "nobody@example.com"})
    pending = http.post("/api/auth/resend-verification", json={"email": "quiet@example.com"})
    assert unknown.status_code == 202
    assert pending.status_code == 202
    assert unknown.json() == pending.json()
    assert pending.json()["detail"].startswith("If an unverified account exists")

    http.post("/api/auth/verify-email", json={"token": verification_token("quiet@example.com")})
    before = verification_token("quiet@example.com")
    verified = http.post("/api/auth/resend-verification", json={"email": "quiet@example.com"})
    assert verified.status_code == 202
    assert verified.json() == unknown.json()
    assert verification_token("quiet@example.com") == before


def test_missing_resend_key_logs_the_link(caplog):
    with caplog.at_level(logging.INFO, logger="app.services.verification"):
        created = client().post(
            "/api/auth/register",
            json={"email": "logged@example.com", "password": "password123"},
        )
    assert created.status_code == 201
    assert "logged@example.com" in caplog.text
    assert "/verify-email?token=" in caplog.text
    assert verification_token("logged@example.com") not in created.text


def test_resend_is_rate_limited_per_address(monkeypatch):
    monkeypatch.setenv("LOGIN_RATE_LIMIT", "2")
    monkeypatch.setenv("LOGIN_RATE_WINDOW_SECONDS", "900")
    get_settings.cache_clear()
    reset_signup_limits()
    try:
        home = TestClient(app, client=("203.0.113.77", 50000))
        for _ in range(2):
            allowed = home.post("/api/auth/resend-verification", json={"email": "limited-resend@example.com"})
            assert allowed.status_code == 202, allowed.text
        blocked = home.post("/api/auth/resend-verification", json={"email": "limited-resend@example.com"})
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Too many confirmation emails. Try again later."
    finally:
        get_settings.cache_clear()
        reset_signup_limits()
