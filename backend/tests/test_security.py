import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings, require_production_secrets
from app.main import app
from app.services.errors import AppError
from app.services.imports import read_bounded
from app.services.rate_limit import reset_signup_limits
from tests.conftest import client


def test_postgres_refuses_placeholder_secrets():
    settings = Settings(
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/postgres",
        jwt_secret="dev-only-change-me",
        cron_secret="dev-cron-secret",
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET and CRON_SECRET"):
        require_production_secrets(settings)


def test_postgres_accepts_long_random_secrets():
    settings = Settings(
        database_url="postgresql+psycopg://postgres:postgres@localhost:5432/postgres",
        jwt_secret="x" * 32,
        cron_secret="y" * 16,
    )
    require_production_secrets(settings)


def test_sqlite_keeps_local_placeholders():
    settings = Settings(
        database_url="sqlite://",
        jwt_secret="dev-only-change-me",
        cron_secret="dev-cron-secret",
    )
    require_production_secrets(settings)


def test_api_docs_are_off_unless_enabled():
    http = client()
    assert http.get("/docs").status_code == 404
    assert http.get("/openapi.json").status_code == 404


def test_login_rate_limit_is_per_address_and_email(monkeypatch):
    monkeypatch.setenv("LOGIN_RATE_LIMIT", "2")
    monkeypatch.setenv("LOGIN_RATE_WINDOW_SECONDS", "900")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "0")
    get_settings.cache_clear()
    reset_signup_limits()
    try:
        http = client()
        created = http.post(
            "/api/auth/register",
            json={"email": "login-limit@example.com", "password": "password123"},
        )
        assert created.status_code == 201, created.text
        home = TestClient(app, client=("203.0.113.30", 50000))
        for _ in range(2):
            ok = home.post(
                "/api/auth/login",
                json={"email": "login-limit@example.com", "password": "wrong-password"},
            )
            assert ok.status_code == 401, ok.text
        blocked = home.post(
            "/api/auth/login",
            json={"email": "login-limit@example.com", "password": "password123"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Too many login attempts. Try again later."
        other_email = home.post(
            "/api/auth/login",
            json={"email": "someone-else@example.com", "password": "password123"},
        )
        assert other_email.status_code == 429
        other_network = TestClient(app, client=("203.0.113.40", 50000))
        still_email = other_network.post(
            "/api/auth/login",
            json={"email": "login-limit@example.com", "password": "password123"},
        )
        assert still_email.status_code == 429
    finally:
        get_settings.cache_clear()
        reset_signup_limits()


class _Chunks:
    def __init__(self) -> None:
        self.reads = 0

    def read(self, size: int = -1) -> bytes:
        self.reads += 1
        return b"x" * (size if size and size > 0 else 1024)


def test_csv_reader_stops_once_the_file_passes_the_cap():
    upload = _Chunks()
    with pytest.raises(AppError, match="1 MB or smaller"):
        read_bounded(upload, limit=1000)
    assert upload.reads == 1
