from app.core.config import get_settings
from app.services.rate_limit import reset_signup_limits
from tests.conftest import client


def test_signup_rate_limit_is_per_address(monkeypatch):
    monkeypatch.setenv("SIGNUP_RATE_LIMIT", "2")
    monkeypatch.setenv("SIGNUP_RATE_WINDOW_SECONDS", "3600")
    get_settings.cache_clear()
    reset_signup_limits()
    try:
        http = client()
        for index in (1, 2):
            created = http.post(
                "/api/auth/register",
                headers={"X-Forwarded-For": "203.0.113.10"},
                json={"email": f"limited-{index}@example.com", "password": "password123"},
            )
            assert created.status_code == 201, created.text
        blocked = http.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "203.0.113.10"},
            json={"email": "limited-3@example.com", "password": "password123"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "Too many signups from this network. Try again later."
        other = http.post(
            "/api/auth/register",
            headers={"X-Forwarded-For": "203.0.113.20"},
            json={"email": "other-network@example.com", "password": "password123"},
        )
        assert other.status_code == 201, other.text
    finally:
        get_settings.cache_clear()
        reset_signup_limits()
