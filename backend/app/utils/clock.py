"""One place for time. Moments are stored in UTC; "night" and "today" are meant at the hotel."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.config import settings


def utc_now() -> datetime:
    return datetime.now(UTC)


def as_utc(at: datetime) -> datetime:
    """Aware UTC time. A time without a zone is UTC, as SQLite returns it."""
    return at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)


def hotel_time(at: datetime | None = None) -> datetime:
    return as_utc(at or utc_now()).astimezone(ZoneInfo(settings.hotel_timezone))


def today() -> date:
    return hotel_time().date()
