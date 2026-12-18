from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.macro_history import MacroObservation, MacroObservationBatch


def observation(**overrides):
    values = {
        "series_id": "US_CPI",
        "observation_period": "2026-11",
        "value": "326.123",
        "unit": "index",
        "source_name": "BLS",
        "source_url": "https://www.bls.gov/",
        "vintage_at": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "retrieved_at": datetime(2026, 12, 18, 14, 0, tzinfo=UTC),
    }
    values.update(overrides)
    return MacroObservation(**values)


def test_normalizes_series_and_retains_vintage():
    item = observation(series_id=" us_cpi ")
    assert item.series_id == "US_CPI"
    assert item.vintage_at.tzinfo == UTC


@pytest.mark.parametrize("period", ["2026-11", "2026-Q4", "2026-11-18"])
def test_accepts_month_quarter_and_daily_periods(period):
    assert observation(observation_period=period).observation_period == period


@pytest.mark.parametrize("period", ["Nov-2026", "2026-13", "2026-Q5", "2026-1"])
def test_rejects_ambiguous_periods(period):
    with pytest.raises(ValidationError):
        observation(observation_period=period)


def test_rejects_naive_vintage_timestamp():
    with pytest.raises(ValidationError, match="часовой пояс"):
        observation(vintage_at=datetime(2026, 12, 18))


def test_rejects_nonfinite_values():
    with pytest.raises(ValidationError):
        observation(value=Decimal("NaN"))


def test_batch_rejects_duplicate_vintage_identity():
    item = observation()
    with pytest.raises(ValidationError, match="повторяющиеся"):
        MacroObservationBatch(observations=[item, item])


def test_different_vintages_are_preserved_in_one_batch():
    first = observation()
    second = observation(
        value="326.2",
        vintage_at=datetime(2026, 12, 19, 13, 30, tzinfo=UTC),
    )
    batch = MacroObservationBatch(observations=[first, second])
    assert len(batch.observations) == 2


def test_rejects_non_http_source_url():
    with pytest.raises(ValidationError):
        observation(source_url="file:///tmp/data.csv")


def test_reads_macro_history_with_parameterized_filters(monkeypatch):
    import sys
    from types import SimpleNamespace

    from john_alpha.macro_history import read_macro_observations

    captured = {}

    class Cursor:
        rowcount = 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query, params):
            captured["query"] = query
            captured["params"] = params

        def fetchall(self):
            return [(
                "US_CPI", "2026-11", Decimal("326.123"), "index", "BLS",
                "https://www.bls.gov/",
                datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
                datetime(2026, 12, 18, 14, 0, tzinfo=UTC),
            )]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=lambda url: Connection()))
    result = read_macro_observations(
        "postgresql://test",
        series_id=" us_cpi ",
        start_period="2026-01",
        end_period="2026-12",
        limit=25,
    )

    assert len(result) == 1
    assert result[0].series_id == "US_CPI"
    assert captured["params"] == ("US_CPI", "2026-01", "2026-12", 25)
    assert "ORDER BY series_id ASC" in captured["query"]
    assert "LIMIT %s" in captured["query"]


def test_rejects_invalid_history_period_filter_before_database_access():
    from john_alpha.macro_history import read_macro_observations

    with pytest.raises(ValueError, match="недопустимую дату"):
        read_macro_observations("postgresql://unused", start_period="2026-02-30")
