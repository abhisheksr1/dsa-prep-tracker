from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlmodel import Session

from app.core.database import get_engine
from app.models import ReviewState
from tests.conftest import auth_header, client


def test_health():
    response = client().get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_register_login_and_me():
    headers = auth_header("grace@example.com")
    me = client().get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "grace@example.com"
    duplicate = client().post(
        "/api/auth/register",
        json={"email": "grace@example.com", "password": "password123"},
    )
    assert duplicate.status_code == 409


def test_question_bank_and_good_review_schedules_one_day():
    headers = auth_header("reviewer@example.com")
    http = client()
    tag = http.post("/api/tags", headers=headers, json={"name": "Sliding Window"})
    assert tag.status_code == 201, tag.text
    company = http.post("/api/companies", headers=headers, json={"name": "Google"})
    assert company.status_code == 201, company.text
    created = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Longest Substring Without Repeating Characters",
            "url": "https://leetcode.com/problems/longest-substring-without-repeating-characters/",
            "difficulty": "medium",
            "notes": "Keep a window of unique chars.",
            "tag_ids": [tag.json()["id"]],
            "company_ids": [company.json()["id"]],
        },
    )
    assert created.status_code == 201, created.text
    question_id = created.json()["id"]
    assert created.json()["tags"][0]["name"] == "Sliding Window"
    detail = http.get(f"/api/questions/{question_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["companies"][0]["name"] == "Google"

    before = datetime.now(timezone.utc)
    review = http.post(
        f"/api/questions/{question_id}/reviews",
        headers=headers,
        json={"rating": "good", "notes": "Missed the shrink step."},
    )
    assert review.status_code == 200, review.text
    body = review.json()
    assert body["review_state"]["interval_days"] == 1
    assert body["review_state"]["repetitions"] == 1
    due_at = datetime.fromisoformat(body["review_state"]["due_at"])
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    assert before + timedelta(hours=23) <= due_at <= before + timedelta(hours=25)

    listed = http.get("/api/questions", headers=headers, params={"tag": tag.json()["id"]})
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    not_due_yet = http.get("/api/reviews/due", headers=headers)
    assert all(item["id"] != question_id for item in not_due_yet.json())

    with Session(get_engine()) as session:
        state = session.get(ReviewState, UUID(question_id))
        state.due_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        session.add(state)
        session.commit()

    due = http.get("/api/reviews/due", headers=headers)
    assert any(item["id"] == question_id for item in due.json())
    assert "Missed the shrink step." in due.json()[0]["recent_logs"][0]["notes"] or any(
        "Missed the shrink step." in (log["notes"] or "")
        for item in due.json()
        if item["id"] == question_id
        for log in item["recent_logs"]
    )


def test_roadmap_order_survives_replace():
    headers = auth_header("roadmap@example.com")
    http = client()
    company = http.post("/api/companies", headers=headers, json={"name": "Amazon"})
    company_id = company.json()["id"]
    ids = []
    for title in ("Two Sum", "Three Sum", "LRU Cache"):
        created = http.post(
            "/api/questions",
            headers=headers,
            json={
                "title": title,
                "url": f"https://leetcode.com/problems/{title.lower().replace(' ', '-')}/",
                "difficulty": "easy",
            },
        )
        assert created.status_code == 201, created.text
        ids.append(created.json()["id"])
    ordered = [ids[2], ids[0], ids[1]]
    saved = http.put(f"/api/companies/{company_id}/roadmap", headers=headers, json={"question_ids": ordered})
    assert saved.status_code == 200, saved.text
    again = http.get(f"/api/companies/{company_id}/roadmap", headers=headers)
    assert [item["question"]["id"] for item in again.json()["items"]] == ordered


def test_dashboard_counts_today_review():
    headers = auth_header("dash@example.com")
    http = client()
    created = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Climbing Stairs",
            "url": "https://leetcode.com/problems/climbing-stairs/",
            "difficulty": "easy",
        },
    )
    question_id = created.json()["id"]
    tag = http.post("/api/tags", headers=headers, json={"name": "DP"})
    http.patch(
        f"/api/questions/{question_id}",
        headers=headers,
        json={"tag_ids": [tag.json()["id"]]},
    )
    http.post(f"/api/questions/{question_id}/reviews", headers=headers, json={"rating": "good"})
    summary = http.get("/api/dashboard/summary", headers=headers)
    assert summary.status_code == 200, summary.text
    assert summary.json()["solved_count"] >= 1
    assert summary.json()["current_streak"] >= 1
    heatmap = http.get("/api/dashboard/heatmap", headers=headers)
    assert any(cell["count"] > 0 for cell in heatmap.json())
    tags = http.get("/api/dashboard/tags", headers=headers)
    dp = next(item for item in tags.json() if item["name"] == "DP")
    assert dp["total"] == 1
    assert dp["learning"] == 1
    assert dp["mastered"] == 0
