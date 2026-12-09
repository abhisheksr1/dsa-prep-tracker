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


def test_change_password_replaces_the_login_password():
    http = client()
    headers = auth_header("changer@example.com")
    missing = http.post("/api/auth/password", json={"current_password": "password123", "new_password": "new-password"})
    assert missing.status_code == 401

    wrong = http.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "not-the-password", "new_password": "new-password"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["detail"] == "Current password is incorrect."

    same = http.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "password123", "new_password": "password123"},
    )
    assert same.status_code == 422

    short = http.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "password123", "new_password": "short"},
    )
    assert short.status_code == 422

    changed = http.post(
        "/api/auth/password",
        headers=headers,
        json={"current_password": "password123", "new_password": "new-password"},
    )
    assert changed.status_code == 204

    old_login = http.post("/api/auth/login", json={"email": "changer@example.com", "password": "password123"})
    assert old_login.status_code == 401
    new_login = http.post("/api/auth/login", json={"email": "changer@example.com", "password": "new-password"})
    assert new_login.status_code == 200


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
    assert body["review_state"]["interval_days"] == 7
    assert body["review_state"]["repetitions"] == 1
    due_at = datetime.fromisoformat(body["review_state"]["due_at"])
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    assert before + timedelta(days=7) - timedelta(minutes=1) <= due_at <= before + timedelta(days=7, minutes=1)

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


def test_csv_import_creates_tags_and_skips_known_urls():
    headers = auth_header("importer@example.com")
    http = client()
    existing = http.post("/api/tags", headers=headers, json={"name": "Array"})
    assert existing.status_code == 201
    csv_text = (
        "title,url,difficulty,tags,companies,frequency\n"
        "Two Sum,https://leetcode.com/problems/two-sum/,Easy,\"Array, Hash Table\",Google,90.2\n"
        "Bad Row,https://leetcode.com/problems/bad/,fierce,DP,,1\n"
        "Two Sum Again,https://leetcode.com/problems/two-sum/,easy,Array,,1\n"
        "Course Schedule,https://leetcode.com/problems/course-schedule/,medium,Graph;DFS,Amazon;Meta,40\n"
    )
    imported = http.post(
        "/api/questions/import",
        headers=headers,
        files={"file": ("questions.csv", csv_text, "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    body = imported.json()
    assert body["created"] == 2
    assert body["skipped"] == 1
    assert body["errors"] == [{"row": 3, "message": "Difficulty must be easy, medium, or hard."}]

    listed = http.get("/api/questions", headers=headers)
    titles = {item["title"]: item for item in listed.json()}
    assert set(titles) == {"Two Sum", "Course Schedule"}
    assert [tag["name"] for tag in titles["Two Sum"]["tags"]] == ["Array", "Hash Table"]
    assert titles["Two Sum"]["tags"][0]["id"] == existing.json()["id"]
    assert [company["name"] for company in titles["Two Sum"]["companies"]] == ["Google"]
    assert [tag["name"] for tag in titles["Course Schedule"]["tags"]] == ["DFS", "Graph"]
    assert [company["name"] for company in titles["Course Schedule"]["companies"]] == ["Amazon", "Meta"]

    again = http.post(
        "/api/questions/import",
        headers=headers,
        files={"file": ("questions.csv", csv_text, "text/csv")},
    )
    assert again.status_code == 200, again.text
    assert again.json()["created"] == 0
    assert again.json()["skipped"] == 3


def test_csv_import_applies_selected_company_to_every_row():
    headers = auth_header("importer-company@example.com")
    http = client()
    company_id = http.post("/api/companies", headers=headers, json={"name": "Stripe"}).json()["id"]
    csv_text = (
        "title,url,difficulty,companies\n"
        "Two Sum,https://leetcode.com/problems/two-sum/,easy,Google\n"
        "Course Schedule,https://leetcode.com/problems/course-schedule/,medium,\n"
    )
    imported = http.post(
        "/api/questions/import",
        headers=headers,
        data={"company_id": company_id},
        files={"file": ("questions.csv", csv_text, "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["created"] == 2

    listed = http.get("/api/questions", headers=headers)
    titles = {item["title"]: item for item in listed.json()}
    assert [company["name"] for company in titles["Two Sum"]["companies"]] == ["Google", "Stripe"]
    assert [company["name"] for company in titles["Course Schedule"]["companies"]] == ["Stripe"]

    meta_id = http.post("/api/companies", headers=headers, json={"name": "Meta"}).json()["id"]
    again = http.post(
        "/api/questions/import",
        headers=headers,
        data={"company_id": meta_id},
        files={"file": ("questions.csv", "title,url,difficulty\nTwo Sum,https://leetcode.com/problems/two-sum/,easy\n", "text/csv")},
    )
    assert again.status_code == 200, again.text
    assert again.json()["created"] == 0
    assert again.json()["skipped"] == 1
    refreshed = {item["title"]: item for item in http.get("/api/questions", headers=headers).json()}
    assert [company["name"] for company in refreshed["Two Sum"]["companies"]] == ["Google", "Meta", "Stripe"]

    missing = http.post(
        "/api/questions/import",
        headers=headers,
        data={"company_id": "00000000-0000-0000-0000-000000000000"},
        files={"file": ("questions.csv", csv_text, "text/csv")},
    )
    assert missing.status_code == 404


def test_csv_import_rejects_a_file_without_required_columns():
    headers = auth_header("importer-bad@example.com")
    response = client().post(
        "/api/questions/import",
        headers=headers,
        files={"file": ("questions.csv", "frequency,acceptance\n1,2\n", "text/csv")},
    )
    assert response.status_code == 422
    assert "title" in response.json()["detail"]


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


def test_company_plan_revisions_replace_the_fixed_ladder():
    headers = auth_header("plan@example.com")
    http = client()
    company_id = http.post("/api/companies", headers=headers, json={"name": "Google"}).json()["id"]
    question_id = http.post(
        "/api/questions",
        headers=headers,
        json={
            "title": "Two Sum",
            "url": "https://leetcode.com/problems/two-sum/",
            "difficulty": "easy",
        },
    ).json()["id"]
    added = http.put(
        f"/api/companies/{company_id}/roadmap",
        headers=headers,
        json={"question_ids": [question_id]},
    )
    assert added.json()["schedule"]["duration_days"] is None
    saved = http.put(
        f"/api/companies/{company_id}/roadmap/schedule",
        headers=headers,
        json={"duration_days": 30, "revision_count": 2},
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["schedule"]["revision_days"] == [15, 30]
    assert body["items"][0]["question"]["step"] == "First attempt"
    assert body["items"][0]["question"]["is_due"] is True

    def review():
        response = http.post(
            f"/api/questions/{question_id}/reviews",
            headers=headers,
            json={"rating": "good"},
        )
        assert response.status_code == 200, response.text
        return response.json()["review_state"]

    assert review()["interval_days"] == 15
    assert review()["interval_days"] == 30
    finished = review()
    assert finished["due_at"] is None
    assert review()["interval_days"] == 7


def test_csv_import_adds_rows_to_the_company_plan():
    headers = auth_header("plan-import@example.com")
    http = client()
    company_id = http.post("/api/companies", headers=headers, json={"name": "Stripe"}).json()["id"]
    http.put(
        f"/api/companies/{company_id}/roadmap/schedule",
        headers=headers,
        json={"duration_days": 30, "revision_count": 1},
    )
    csv_text = (
        "title,url,difficulty\n"
        "Two Sum,https://leetcode.com/problems/two-sum/,easy\n"
        "Three Sum,https://leetcode.com/problems/3sum/,medium\n"
    )
    imported = http.post(
        f"/api/companies/{company_id}/roadmap/import",
        headers=headers,
        files={"file": ("stripe.csv", csv_text, "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    body = imported.json()
    assert body["created"] == 2
    assert body["added"] == 2
    assert [item["question"]["title"] for item in body["roadmap"]["items"]] == ["Two Sum", "Three Sum"]
    assert body["roadmap"]["schedule"]["revision_days"] == [30]
    assert body["roadmap"]["items"][0]["question"]["step"] == "First attempt"
    assert body["roadmap"]["items"][1]["question"]["step"] == "First attempt"


def test_question_list_requires_every_selected_tag_and_company():
    headers = auth_header("filters@example.com")
    http = client()
    tags = [
        http.post("/api/tags", headers=headers, json={"name": name}).json()["id"]
        for name in ("Array", "Graph", "DP")
    ]
    companies = [
        http.post("/api/companies", headers=headers, json={"name": name}).json()["id"]
        for name in ("Google", "Meta", "Stripe")
    ]

    def add(title: str, tag_ids: list[str], company_ids: list[str]) -> None:
        created = http.post(
            "/api/questions",
            headers=headers,
            json={
                "title": title,
                "url": f"https://example.com/{title.lower().replace(' ', '-')}",
                "difficulty": "easy",
                "tag_ids": tag_ids,
                "company_ids": company_ids,
            },
        )
        assert created.status_code == 201, created.text

    add("Two Sum", [tags[0]], [companies[0]])
    add("Clone Graph", [tags[1]], [companies[1]])
    add("Coin Change", [tags[2]], [companies[2]])
    add("Course Schedule", [tags[0], tags[1]], [companies[0], companies[1]])
    add("Merge Intervals", [tags[0]], [companies[0], companies[1], companies[2]])

    adobe_like = http.get("/api/questions", headers=headers, params={"company_id": companies[0]})
    assert {item["title"] for item in adobe_like.json()} == {"Two Sum", "Course Schedule", "Merge Intervals"}

    both_topics = http.get("/api/questions", headers=headers, params=[("tag", tags[0]), ("tag", tags[1])])
    assert {item["title"] for item in both_topics.json()} == {"Course Schedule"}

    both_companies = http.get(
        "/api/questions",
        headers=headers,
        params=[("company_id", companies[0]), ("company_id", companies[1])],
    )
    assert {item["title"] for item in both_companies.json()} == {"Course Schedule", "Merge Intervals"}

    missing_pair = http.get(
        "/api/questions",
        headers=headers,
        params=[("company_id", companies[1]), ("company_id", companies[2])],
    )
    assert {item["title"] for item in missing_pair.json()} == {"Merge Intervals"}

    topic_and_company = http.get(
        "/api/questions",
        headers=headers,
        params=[("tag", tags[0]), ("company_id", companies[1])],
    )
    assert {item["title"] for item in topic_and_company.json()} == {"Course Schedule", "Merge Intervals"}

    single = http.get("/api/questions", headers=headers, params={"tag": tags[2]})
    assert [item["title"] for item in single.json()] == ["Coin Change"]


def test_frontend_files_and_client_routes(tmp_path, monkeypatch):
    index = tmp_path / "index.html"
    index.write_text("<!doctype html><title>prep</title>")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log(1)")
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    from app.main import create_app
    from fastapi.testclient import TestClient

    http = TestClient(create_app())
    assert http.get("/").text == index.read_text()
    assert http.get("/questions").text == index.read_text()
    assert http.get("/assets/app.js").text == "console.log(1)"
    missing = http.get("/api/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Not found"
