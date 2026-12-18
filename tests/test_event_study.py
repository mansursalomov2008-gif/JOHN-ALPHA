from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.event_study import EventStudyRequest, run_event_study


def make_request(**overrides):
    values = {
        "event_id": "US-CPI-2026-12",
        "symbol": "EURUSD",
        "event_time_utc": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "instrument_price_before": Decimal("1.1700"),
        "benchmark_symbol": "DXY",
        "benchmark_price_before": Decimal("100"),
        "quote_convention": "mid",
        "data_source": "test-fixture",
        "observations": [
            {"minutes_after": 1, "instrument_price": "1.1710", "benchmark_price": "99.9"},
            {"minutes_after": 5, "instrument_price": "1.1683", "benchmark_price": "100.2"},
            {"minutes_after": 15, "instrument_price": "1.1690", "benchmark_price": "100.1"},
        ],
    }
    values.update(overrides)
    return EventStudyRequest(**values)


def test_calculates_multi_horizon_returns_and_benchmark_adjustment():
    result = run_event_study(make_request())
    assert [w.minutes_after for w in result.windows] == [1, 5, 15]
    assert result.windows[0].instrument_return_percent.quantize(Decimal("0.0001")) == Decimal("0.0855")
    assert result.windows[0].benchmark_adjusted_return_percentage_points is not None
    assert result.benchmark_symbol == "DXY"


def test_without_benchmark_returns_are_still_available():
    req = make_request(
        benchmark_symbol=None,
        benchmark_price_before=None,
        observations=[
            {"minutes_after": 5, "instrument_price": "1.1710"}
        ],
    )
    result = run_event_study(req)
    assert result.windows[0].benchmark_return_percent is None
    assert result.windows[0].benchmark_adjusted_return_percentage_points is None


def test_rejects_unsorted_or_duplicate_windows():
    with pytest.raises(ValidationError):
        make_request(observations=[
            {"minutes_after": 5, "instrument_price": "1.17", "benchmark_price": "100"},
            {"minutes_after": 1, "instrument_price": "1.17", "benchmark_price": "100"},
        ])


def test_requires_benchmark_prices_for_all_windows():
    with pytest.raises(ValidationError):
        make_request(observations=[
            {"minutes_after": 5, "instrument_price": "1.17"}
        ])


def test_requires_timezone_aware_event_time():
    with pytest.raises(ValidationError):
        make_request(event_time_utc=datetime(2026, 12, 18, 13, 30))


def test_rejects_benchmark_fields_without_symbol():
    with pytest.raises(ValidationError):
        make_request(benchmark_symbol=None, benchmark_price_before=Decimal("100"))


def test_source_and_caveats_are_preserved():
    result = run_event_study(make_request())
    assert result.data_source == "test-fixture"
    assert any("причинность" in item for item in result.limitations)
