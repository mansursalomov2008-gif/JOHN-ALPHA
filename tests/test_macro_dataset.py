import sys
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from john_alpha.macro_dataset import read_point_in_time_macro_dataset


def _row(vintage_day: int, value: str):
    return (
        "US_CPI", "2026-10", Decimal(value), "index", "FRED (CPIAUCSL)",
        "https://fred.stlouisfed.org/series/CPIAUCSL",
        datetime(2026, 11, vintage_day, tzinfo=UTC),
        datetime(2026, 12, 1, tzinfo=UTC),
    )


def test_dataset_query_uses_as_of_cutoff_and_latest_vintage(monkeypatch):
    captured = {}

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params):
            captured["query"] = query
            captured["params"] = params

        def fetchall(self):
            return [_row(15, "325.1")]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(
        connect=lambda url: Connection()
    ))
    result = read_point_in_time_macro_dataset(
        "postgresql://test",
        as_of=datetime(2026, 11, 20, 15, 0, tzinfo=UTC),
        series_ids=[" us_cpi ", "US_CPI"],
        limit=100,
    )

    assert result.observation_count == 1
    assert result.truncated is False
    assert result.series_ids == ["US_CPI"]
    assert result.observations[0].value == Decimal("325.1")
    assert captured["params"] == (
        ["US_CPI"], datetime(2026, 11, 20, 15, 0, tzinfo=UTC), 101
    )
    assert "vintage_at <= %s" in captured["query"]
    assert "vintage_at DESC" in captured["query"]
    assert "DISTINCT ON (series_id, observation_period, source_name)" in captured["query"]


@pytest.mark.parametrize("cutoff", [
    datetime(2026, 11, 20),
])
def test_dataset_rejects_naive_as_of_before_database_access(cutoff):
    with pytest.raises(ValueError, match="часовой пояс"):
        read_point_in_time_macro_dataset(
            "postgresql://unused", as_of=cutoff, series_ids=["US_CPI"]
        )


def test_dataset_rejects_invalid_series_and_limits():
    cutoff = datetime(2026, 11, 20, tzinfo=UTC)
    with pytest.raises(ValueError, match="идентификатор"):
        read_point_in_time_macro_dataset(
            "postgresql://unused", as_of=cutoff, series_ids=["US CPI"]
        )
    with pytest.raises(ValueError, match="от 1 до 5000"):
        read_point_in_time_macro_dataset(
            "postgresql://unused", as_of=cutoff, series_ids=["US_CPI"], limit=5001
        )


def test_dataset_flags_truncation_and_returns_only_requested_limit(monkeypatch):
    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, query, params):
            assert params[2] == 2  # requested limit + one sentinel row
        def fetchall(self):
            return [_row(15, "325.1"), _row(16, "326.0")]

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(
        connect=lambda url: Connection()
    ))
    result = read_point_in_time_macro_dataset(
        "postgresql://test",
        as_of=datetime(2026, 11, 20, 15, 0, tzinfo=UTC),
        series_ids=["US_CPI"],
        limit=1,
    )

    assert result.observation_count == 1
    assert len(result.observations) == 1
    assert result.truncated is True
    assert "truncated=true" in result.caveat
