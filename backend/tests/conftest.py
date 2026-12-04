import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-key-with-32-bytes-min"
os.environ["CRON_SECRET"] = "test-cron-secret"
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["RESEND_API_KEY"] = ""
os.environ["APP_URL"] = "http://localhost:5173"
os.environ["SIGNUP_RATE_LIMIT"] = "1000"
os.environ["LOGIN_RATE_LIMIT"] = "1000"
os.environ["TRUSTED_PROXY_HOPS"] = "0"
os.environ["EXPOSE_API_DOCS"] = "false"

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import get_engine, init_db

get_settings.cache_clear()
get_engine.cache_clear()
init_db()

from app.main import app  # noqa: E402


pytest_client = None


def client() -> TestClient:
    global pytest_client
    if pytest_client is None:
        pytest_client = TestClient(app)
    return pytest_client


def auth_header(email: str = "ada@example.com") -> dict[str, str]:
    http = client()
    http.post("/api/auth/register", json={"email": email, "password": "password123"})
    login = http.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
