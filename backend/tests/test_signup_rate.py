from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services.rate_limit import reset_signup_limits


def test_signup_rate_limit_is_per_address(monkeypatch):
    monkeypatch.setenv("SIGNUP_RATE_LIMIT", "2")
    monkeypatch.setenv("SIGNUP_RATE_WINDOW_SECONDS", "3600")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "0")
    get_settings.cache_clear()
    reset_signup_limits()
    try:
        home = TestClient(app, client=("203.0.113.10", 50000))
        for index in (1, 2):
            created = home.post(
                "/api/auth/register",
                headers={"X-Forwarded-For": "198.51.100.8"},
                json={"email": f"limited-{index}@example.com", "password": "password123"},
            )
            assert created.status_code == 201, created.text
        blocked = home.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "198.51.100.9"},
            json={"email": "limited-3@example.com", "password": "password123"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Too many signups from this network. Try again later."
        other = TestClient(app, client=("203.0.113.20", 50000))
        allowed = other.post(
            "/api/auth/register",
            json={"email": "other-network@example.com", "password": "password123"},
        )
        assert allowed.status_code == 201, allowed.text
    finally:
        get_settings.cache_clear()
        reset_signup_limits()


def test_forwarded_for_uses_only_the_proxy_appended_address(monkeypatch):
    monkeypatch.setenv("SIGNUP_RATE_LIMIT", "1")
    monkeypatch.setenv("SIGNUP_RATE_WINDOW_SECONDS", "3600")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    get_settings.cache_clear()
    reset_signup_limits()
    try:
        http = TestClient(app, client=("10.0.0.8", 443))
        first = http.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "198.51.100.50, 203.0.113.10"},
            json={"email": "proxy-1@example.com", "password": "password123"},
        )
        assert first.status_code == 201, first.text
        spoofed = http.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "198.51.100.77, 203.0.113.10"},
            json={"email": "proxy-2@example.com", "password": "password123"},
        )
        assert spoofed.status_code == 429
        other = http.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "198.51.100.77, 203.0.113.20"},
            json={"email": "proxy-3@example.com", "password": "password123"},
        )
        assert other.status_code == 201, other.text
    finally:
        get_settings.cache_clear()
        reset_signup_limits()
