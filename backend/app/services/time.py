from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.models import User
from app.services.errors import AppError


def user_zone(user: User) -> ZoneInfo:
    try:
        return ZoneInfo(user.timezone)
    except Exception as exc:
        raise AppError(f"Unknown timezone: {user.timezone}", status_code=400) from exc


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def end_of_local_day(user: User, now: datetime | None = None) -> datetime:
    current = as_utc(now or datetime.now(timezone.utc)).astimezone(user_zone(user))
    return current.replace(hour=23, minute=59, second=59, microsecond=999999)


def local_date(value: datetime, zone: ZoneInfo) -> date:
    return as_utc(value).astimezone(zone).date()


def start_of_local_day(day: date, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=zone)


def shift_days(day: date, days: int) -> date:
    return day + timedelta(days=days)
