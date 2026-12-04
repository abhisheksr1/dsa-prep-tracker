# DSA Prep Tracker

Solo LeetCode practice log. You record questions you have solved, group them into company roadmaps, and a spaced-repetition schedule tells you when to try them again.

## Layout

- `backend/` — FastAPI, SQLModel, Alembic, and the pure scheduler in `app/srs/algorithm.py`
- `frontend/` — React + Vite

Python is managed with uv. `uv init` created the backend project and `.venv`. Dependencies live in that environment after `uv sync`.

## Local API

```bash
cd backend
cp .env.example .env
uv sync --native-tls
uv run --native-tls uvicorn app.main:app --reload
```

The example `.env` uses a local SQLite file so the app runs before Supabase is connected. Tables are created automatically for SQLite. For Postgres, point `DATABASE_URL` at Supabase and run:

```bash
uv run --native-tls alembic upgrade head
```

Use the Supabase **session pooler** on port `5432` (`aws-0-<region>.pooler.supabase.com`) with username `postgres.<project-ref>` and `sslmode=require`. Change the scheme to `postgresql+psycopg://`. The direct host `db.<project-ref>.supabase.co` is IPv6-only, so it fails on typical app hosts. Do not use the transaction pooler on port `6543`.

```bash
uv run --native-tls pytest
```

## Local UI

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The dev server proxies `/api` to `http://127.0.0.1:8000`.

## Schedule

The first three successful reviews use a fixed ladder: 1 day, 7 days, then 30 days. From the fourth Good review on, the interval is the previous interval times the ease factor. Ease starts at 2.5 and moves with Again / Hard / Good / Easy the way Anki’s SM-2 variant does. Again restarts the ladder at 1 day.

## Daily digest

Set `RESEND_API_KEY`, `RESEND_FROM`, and `SCHEDULER_ENABLED=true`. The process checks every 6 hours and sends one email per user after `digest_hour` in that user’s timezone. A second scan on the same local day does not send again.

You can trigger it by hand:

```bash
curl -X POST "http://127.0.0.1:8000/api/internal/review-scan?force=true" \
  -H "X-Cron-Secret: $CRON_SECRET"
```

`force=true` skips the hour check. It still respects the one-email-per-day log.

## Deploy

The production image serves the React app and the API on one always-on host. The browser calls `/api` on that same origin. Leave `VITE_API_URL` unset.

- **Database:** Supabase Postgres. Set `DATABASE_URL` to the session pooler string (`postgresql+psycopg://postgres.<project-ref>:[password]@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require`). The container also runs `alembic upgrade head` on startup.
- **Secrets:** set `JWT_SECRET` and `CRON_SECRET` to long random strings. The process exits on Postgres if either is missing, short, or still a placeholder from `.env.example`.
- **App:** Railway, from the repo root Dockerfile. The service must stay awake so APScheduler can run. Set `SCHEDULER_ENABLED=true`. The image sets `TRUSTED_PROXY_HOPS=1`, so signup and login limits use the client address Railway appends. Leave `EXPOSE_API_DOCS` unset so `/docs` stays off.
- **Public URL:** set `APP_URL` and `CORS_ORIGINS` to the Railway origin, with no trailing slash. Review links look like `{APP_URL}/questions/{id}`.
- **Email:** `RESEND_API_KEY` and a verified `RESEND_FROM` address. `onboarding@resend.dev` only delivers to the address on the Resend account.
- **Cron fallback:** if the host sleeps, call `POST /api/internal/review-scan` every 6 hours with header `X-Cron-Secret` set to `CRON_SECRET`, and you can leave the in-process scheduler off.
