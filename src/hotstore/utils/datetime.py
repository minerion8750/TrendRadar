"""Datetime helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timezone
from zoneinfo import ZoneInfo

DEFAULT_TZ = ZoneInfo("Australia/Melbourne")


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_ts(dt: datetime, fmt: str = "%Y%m%d_%H%M%S") -> str:
    return ensure_utc(dt).strftime(fmt)


def to_day(dt: datetime) -> str:
    return ensure_utc(dt).strftime("%Y-%m-%d")


def to_local(dt: datetime, tz: ZoneInfo | None = None) -> datetime:
    tz = tz or DEFAULT_TZ
    return ensure_utc(dt).astimezone(tz)


__all__ = ["utc_now", "ensure_utc", "format_ts", "to_day", "to_local", "DEFAULT_TZ"]
