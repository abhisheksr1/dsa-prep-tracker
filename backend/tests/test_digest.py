from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlmodel import Session, select

from app.core.database import get_engine
from app.models import DigestLog, ReviewState, User
from app.services.digest import run_daily_digest
from tests.conftest import auth_header, client


def test_forced_scan_sends_once_per_local_day(monkeypatch):
    headers = auth_header("digest@example.com")
    http = client()
    created = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Number of Islands",
            "url": "https://leetcode.com/problems/number-of-islands/",
            "difficulty": "medium",
            "notes": "Flood fill.",
        },
    )
    question_id = created.json()["id"]
    reviewed = http.post(
        f"/api/questions/{question_id}/reviews",
        headers=headers,
        json={"rating": "good", "notes": "Watch the visited set."},
    )
    assert reviewed.status_code == 200, reviewed.text

    with Session(get_engine()) as session:
        state = session.get(ReviewState, UUID(question_id))
        assert state is not None
        state.due_at = datetime.now(timezone.utc) - timedelta(hours=1)
        session.add(state)
        session.commit()

    sent: list[tuple[str, str]] = []

    def fake_sender(to: str, subject: str, html_body: str) -> None:
        sent.append((to, html_body))

    monkeypatch.setattr("app.api.routes.internal.send_email", fake_sender)
    first = http.post("/api/internal/review-scan", headers={"X-Cron-Secret": "test-cron-secret"}, params={"force": "true"})
    second = http.post("/api/internal/review-scan", headers={"X-Cron-Secret": "test-cron-secret"}, params={"force": "true"})
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    digest_messages = [body for to, body in sent if to == "digest@example.com"]
    assert len(digest_messages) == 1
    assert "Number of Islands" in digest_messages[0]
    assert "Watch the visited set." in digest_messages[0]
    assert f"/questions/{question_id}" in digest_messages[0]
    assert first.json()["sent"] >= 1
    assert second.json()["sent"] == 0

    with Session(get_engine()) as session:
        logs = session.exec(select(DigestLog)).all()
        assert len(logs) >= 1


def test_hour_gate_skips_early_send():
    headers = auth_header("early@example.com")
    http = client()
    created = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Course Schedule",
            "url": "https://leetcode.com/problems/course-schedule/",
            "difficulty": "medium",
        },
    )
    question_id = created.json()["id"]
    http.post(f"/api/questions/{question_id}/reviews", headers=headers, json={"rating": "good"})
    with Session(get_engine()) as session:
        state = session.get(ReviewState, UUID(question_id))
        assert state is not None
        state.due_at = datetime(2026, 9, 26, 1, 0, tzinfo=timezone.utc)
        session.add(state)
        session.commit()
        calls: list[str] = []
        result = run_daily_digest(
            session,
            now=datetime(2026, 9, 26, 2, 0, tzinfo=timezone.utc),
            sender=lambda to, subject, html_body: calls.append(to),
            force=False,
        )
    assert "early@example.com" not in calls
    assert result.sent == 0 or "early@example.com" not in calls


def test_digest_skips_an_unconfirmed_mailbox():
    email = "unconfirmed-digest@example.com"
    headers = auth_header(email)
    http = client()
    created = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Unconfirmed Islands",
            "url": "https://leetcode.com/problems/number-of-islands/",
            "difficulty": "medium",
        },
    )
    question_id = created.json()["id"]
    reviewed = http.post(
        f"/api/questions/{question_id}/reviews",
        headers=headers,
        json={"rating": "good"},
    )
    assert reviewed.status_code == 200, reviewed.text
    with Session(get_engine()) as session:
        state = session.get(ReviewState, UUID(question_id))
        assert state is not None
        state.due_at = datetime.now(timezone.utc) - timedelta(hours=1)
        user = session.exec(select(User).where(User.email == email)).one()
        user.email_verified_at = None
        session.add(state)
        session.add(user)
        session.commit()
        calls: list[str] = []
        run_daily_digest(session, sender=lambda to, subject, html_body: calls.append(to), force=True)
    assert email not in calls
