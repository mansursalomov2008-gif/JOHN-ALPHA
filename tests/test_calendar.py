"""Tests for configurable Forex session calendars."""
from datetime import UTC, date, datetime, time

import pytest

from john_alpha.market_data.calendar import (
    SessionCalendar,
    WeeklySession,
    audit_expected_bars,
    expected_bar_timestamps,
)


@pytest.fixture
def weekday_calendar() -> SessionCalendar:
    return SessionCalendar(
        sessions=tuple(WeeklySession(day, time(0, 0), time(0, 0)) for day in range(5)),
        holidays=frozenset({date(2025, 1, 2)}),
    )


def test_expected_bars_skip_weekends_and_explicit_holidays(weekday_calendar: SessionCalendar) -> None:
    bars = expected_bar_timestamps(
        datetime(2025, 1, 1, tzinfo=UTC),
        datetime(2025, 1, 5, 23, 45, tzinfo=UTC),
        interval_minutes=15,
        calendar=weekday_calendar,
    )
    assert bars
    assert all(item.weekday() < 5 for item in bars)
    assert all(item.date() != date(2025, 1, 2) for item in bars)


def test_cross_midnight_session_is_supported() -> None:
    calendar = SessionCalendar((WeeklySession(4, time(22, 0), time(2, 0)),))
    assert calendar.is_open(datetime(2025, 1, 3, 23, 0, tzinfo=UTC))
    assert calendar.is_open(datetime(2025, 1, 4, 1, 0, tzinfo=UTC))
    assert not calendar.is_open(datetime(2025, 1, 4, 3, 0, tzinfo=UTC))


def test_audit_compares_expected_bars_and_detects_duplicates(weekday_calendar: SessionCalendar) -> None:
    observed = [
        datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2025, 1, 1, 0, 30, tzinfo=UTC),
    ]
    report = audit_expected_bars(
        observed,
        start=datetime(2025, 1, 1, tzinfo=UTC),
        end=datetime(2025, 1, 1, 0, 45, tzinfo=UTC),
        interval_minutes=15,
        calendar=weekday_calendar,
    )
    assert report["expected_bars"] == 4
    assert report["duplicates"] == 1
    assert report["missing_expected_bars"] == 2


def test_naive_timestamps_are_rejected(weekday_calendar: SessionCalendar) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        weekday_calendar.is_open(datetime(2025, 1, 1))
