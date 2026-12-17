"""Canonical timeframe definitions and UTC bucket boundaries.

UTC is the storage convention. Daily/weekly/monthly boundaries here are
calendar boundaries, not broker-specific FX session boundaries.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

TIMEFRAME_MINUTES: dict[str, int | None] = {
    "m1": 1,
    "m5": 5,
    "m15": 15,
    "m30": 30,
    "h1": 60,
    "h4": 240,
    "d1": 1440,
    "w1": 10080,
    "mn1": None,
}

TIMEFRAME_ORDER = ("m1", "m5", "m15", "m30", "h1", "h4", "d1", "w1", "mn1")


def normalize_timeframe(value: str) -> str:
    """Return a supported canonical timeframe or raise ValueError."""
    normalized = value.strip().lower()
    if normalized not in TIMEFRAME_MINUTES:
        raise ValueError(f"unsupported timeframe: {value}")
    return normalized


def bucket_start(timestamp: datetime, timeframe: str) -> datetime:
    """Return the UTC start of the calendar bucket containing timestamp."""
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    ts = timestamp.astimezone(timezone.utc)
    tf = normalize_timeframe(timeframe)
    if tf == "mn1":
        return ts.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if tf == "w1":
        monday = ts.date() - timedelta(days=ts.weekday())
        return datetime(monday.year, monday.month, monday.day, tzinfo=timezone.utc)
    minutes = TIMEFRAME_MINUTES[tf]
    assert minutes is not None
    if minutes >= 1440:
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)
    minute_of_day = ts.hour * 60 + ts.minute
    aligned = (minute_of_day // minutes) * minutes
    return ts.replace(
        hour=aligned // 60,
        minute=aligned % 60,
        second=0,
        microsecond=0,
    )
