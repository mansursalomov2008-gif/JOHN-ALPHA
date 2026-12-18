from datetime import UTC, datetime
import sys
from types import SimpleNamespace

import pytest

from john_alpha.macro_coverage import (
    MacroCoverageRequest,
    assess_macro_coverage,
    expected_periods,
)


def test_expected_monthly_and_quarterly_periods():
    assert expected_periods("2026-01", "2026-03", "monthly") == [
        "2026-01", "2026-02", "2026-03"
    ]
    assert expected_periods("2025-Q4", "2026-Q2", "quarterly") == [
        "2025-Q4", "2026-Q1", "2026-Q2"
    ]


def test_expected_daily_periods_and_invalid_range():
    assert expected_periods("2026-01-01", "2026-01-03", "daily") == [
        "2026-01-01", "2026-01-02", "2026-01-03"
    ]
    with pytest.raises(ValueError, match="позже"):
        expected_periods("2026-03", "2026-01", "monthly")


def test_coverage_report_detects_gaps_and_multiple_sources(monkeypatch):
    captured = {}

    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params):
            captured["query"], captured["params"] = query, params
        def fetchall(self):
            return [
                ("US_CPI", "2026-01", 1, 2, datetime(2026, 1, 2, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC)),
                ("US_CPI", "2026-03", 2, 3, datetime(2026, 3, 2, tzinfo=UTC), datetime(2026, 4, 1, tzinfo=UTC)),
            ]

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(
        connect=lambda url: Connection()
    ))
    request = MacroCoverageRequest(
        series_ids=["us_cpi", "US_CPI"],
        start_period="2026-01",
        end_period="2026-03",
        frequency="monthly",
    )
    report = assess_macro_coverage("postgresql://test", request=request)
    item = report.series[0]
    assert item.expected_periods == 3
    assert item.observed_periods == 2
    assert item.missing_periods == ["2026-02"]
    assert item.coverage_percent == 66.67
    assert item.multiple_source_periods == ["2026-03"]
    assert item.vintage_rows == 5
    assert item.oldest_vintage_at == datetime(2026, 1, 2, tzinfo=UTC)
    assert item.latest_vintage_at == datetime(2026, 4, 1, tzinfo=UTC)
    assert report.backtest_ready is False
    assert captured["params"] == (["US_CPI"], "2026-01", "2026-03")
    assert "COUNT(DISTINCT source_name)" in captured["query"]
    assert "MAX(vintage_at)" in captured["query"]


def test_complete_coverage_is_backtest_ready_only_for_calendar_presence(monkeypatch):
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params): pass
        def fetchall(self):
            return [("FEDFUNDS", "2026-01", 1, 1, datetime(2026, 1, 2, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)), ("FEDFUNDS", "2026-02", 1, 1, datetime(2026, 2, 2, tzinfo=UTC), datetime(2026, 2, 2, tzinfo=UTC))]

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(
        connect=lambda url: Connection()
    ))
    report = assess_macro_coverage(
        "postgresql://test",
        request=MacroCoverageRequest(
            series_ids=["FEDFUNDS"], start_period="2026-01",
            end_period="2026-02", frequency="monthly"
        ),
    )
    assert report.backtest_ready is True
    assert report.series[0].coverage_percent == 100.0


def test_coverage_rejects_invalid_frequency_period_and_series():
    with pytest.raises(ValueError, match="monthly"):
        expected_periods("2026-Q1", "2026-Q2", "monthly")
    with pytest.raises(ValueError, match="идентификатор"):
        assess_macro_coverage(
            "postgresql://unused",
            request=MacroCoverageRequest(
                series_ids=["US CPI"], start_period="2026-01",
                end_period="2026-02", frequency="monthly"
            ),
        )
