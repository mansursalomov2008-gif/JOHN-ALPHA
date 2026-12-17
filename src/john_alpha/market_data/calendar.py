"""Configurable UTC trading-session calendar for historical FX data audits.

No universal DST assumption is embedded. Configure session times from the
provider's documented convention and supply explicit holiday/closure dates.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable

UTC = timezone.utc


@dataclass(frozen=True, slots=True)
class WeeklySession:
    weekday: int  # Monday=0 ... Sunday=6
    open_time: time
    close_time: time

    def __post_init__(self) -> None:
        if not 0 <= self.weekday <= 6:
            raise ValueError("weekday must be between 0 and 6")
        if self.open_time.tzinfo is not None or self.close_time.tzinfo is not None:
            raise ValueError("session times must be naive UTC wall-clock times")


@dataclass(frozen=True, slots=True)
class SessionCalendar:
    sessions: tuple[WeeklySession, ...]
    holidays: frozenset[date] = frozenset()
    extra_closures: frozenset[date] = frozenset()

    def is_open(self, timestamp: datetime) -> bool:
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        point = timestamp.astimezone(UTC)
        if point.date() in self.holidays or point.date() in self.extra_closures:
            return False
        minute = point.hour * 60 + point.minute
        for session in self.sessions:
            start = session.open_time.hour * 60 + session.open_time.minute
            end = session.close_time.hour * 60 + session.close_time.minute
            if session.open_time == session.close_time:
                if point.weekday() == session.weekday:
                    return True
            elif start < end:
                if point.weekday() == session.weekday and start <= minute < end:
                    return True
            else:
                if point.weekday() == session.weekday and minute >= start:
                    return True
                if point.weekday() == (session.weekday + 1) % 7 and minute < end:
                    return True
        return False


def expected_bar_timestamps(
    start: datetime,
    end: datetime,
    *,
    interval_minutes: int,
    calendar: SessionCalendar,
) -> list[datetime]:
    """Generate expected UTC bar opens within configured sessions, excluding closures."""
    if interval_minutes <= 0:
        raise ValueError("interval_minutes must be positive")
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("start and end must be timezone-aware")
    cursor = start.astimezone(UTC)
    stop = end.astimezone(UTC)
    if stop < cursor:
        raise ValueError("end must not be before start")
    step = timedelta(minutes=interval_minutes)
    output: list[datetime] = []
    while cursor <= stop:
        if calendar.is_open(cursor):
            output.append(cursor)
        cursor += step
    return output


def audit_expected_bars(
    observed: Iterable[datetime],
    *,
    start: datetime,
    end: datetime,
    interval_minutes: int,
    calendar: SessionCalendar,
) -> dict[str, object]:
    """Compare observed timestamps against calendar-expected bar opens."""
    expected = set(expected_bar_timestamps(
        start, end, interval_minutes=interval_minutes, calendar=calendar
    ))
    normalized: list[datetime] = []
    for value in observed:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed timestamps must be timezone-aware")
        normalized.append(value.astimezone(UTC))
    seen = set(normalized)
    return {
        "expected_bars": len(expected),
        "observed_rows": len(normalized),
        "observed_unique": len(seen),
        "duplicates": len(normalized) - len(seen),
        "missing_expected_bars": len(expected - seen),
        "unexpected_observed_bars": len(seen - expected),
        "calendar_basis": "explicit_configured_utc_sessions_and_closures",
    }
