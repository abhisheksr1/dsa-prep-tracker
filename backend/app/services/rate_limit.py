import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.services.errors import AppError

_hits: dict[str, deque[float]] = defaultdict(deque)


def reset_signup_limits() -> None:
    _hits.clear()


def client_address(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client is None:
        return "unknown"
    return request.client.host


def enforce_signup_limit(request: Request) -> None:
    settings = get_settings()
    limit = settings.signup_rate_limit
    if limit <= 0:
        return
    now = time.monotonic()
    bucket = _hits[client_address(request)]
    cutoff = now - settings.signup_rate_window_seconds
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise AppError("Too many signups from this network. Try again later.", status_code=429)
    bucket.append(now)
