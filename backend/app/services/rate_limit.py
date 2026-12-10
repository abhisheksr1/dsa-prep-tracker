import ipaddress
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.services.errors import AppError

_hits: dict[str, deque[float]] = defaultdict(deque)


def reset_signup_limits() -> None:
    _hits.clear()


def _peer(request: Request) -> str:
    if request.client is None or not request.client.host:
        return "unknown"
    return request.client.host


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def client_address(request: Request) -> str:
    """Return the client address a rate limit can trust.

    The leftmost X-Forwarded-For entry is chosen by the caller, so it is ignored.
    With trusted_proxy_hops=1, only the rightmost entry counts: that is the
    address the reverse proxy appended from the TCP connection.
    """
    peer = _peer(request)
    hops = get_settings().trusted_proxy_hops
    if hops <= 0:
        return peer
    forwarded = request.headers.get("x-forwarded-for")
    if not forwarded:
        return peer
    parts = [item.strip() for item in forwarded.split(",") if item.strip()]
    if len(parts) < hops:
        return peer
    host = parts[-hops].split("%", 1)[0]
    if host.startswith("[") and "]" in host:
        host = host[1 : host.index("]")]
    elif host.count(":") == 1 and host.rsplit(":", 1)[1].isdigit():
        host = host.rsplit(":", 1)[0]
    if not _is_ip(host):
        return peer
    return host


def _enforce(bucket_key: str, limit: int, window_seconds: int, message: str) -> None:
    if limit <= 0:
        return
    now = time.monotonic()
    bucket = _hits[bucket_key]
    cutoff = now - window_seconds
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise AppError(message, status_code=429)
    bucket.append(now)


def enforce_signup_limit(request: Request) -> None:
    settings = get_settings()
    _enforce(
        f"signup:{client_address(request)}",
        settings.signup_rate_limit,
        settings.signup_rate_window_seconds,
        "Too many signups from this network. Try again later.",
    )


def enforce_password_change_limit(user_id: str) -> None:
    settings = get_settings()
    _enforce(
        f"password:{user_id}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
        "Too many password change attempts. Try again later.",
    )


def enforce_resend_limit(request: Request, email: str) -> None:
    settings = get_settings()
    address = client_address(request)
    identity = email.strip().lower()[:255]
    message = "Too many confirmation emails. Try again later."
    _enforce(
        f"resend-ip:{address}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
        message,
    )
    _enforce(
        f"resend-email:{identity}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
        message,
    )


def enforce_login_limit(request: Request, email: str) -> None:
    settings = get_settings()
    address = client_address(request)
    identity = email.strip().lower()[:255]
    message = "Too many login attempts. Try again later."
    _enforce(
        f"login-ip:{address}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
        message,
    )
    _enforce(
        f"login-email:{identity}",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
        message,
    )
