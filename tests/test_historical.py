"""Tests for historical OHLCV validation and aggregation."""
from datetime import UTC, datetime
from decimal import Decimal
from io import StringIO

import pytest

from john_alpha.market_data.historical import (
    Candle,
    HistoricalDataError,
    aggregate_candles,
    audit_history,
    read_ohlcv_csv,
)


def make_candle(minute: int, *, high: str = "1.12", low: str = "1.09", open_: str = "1.10", close: str = "1.11", volume: str = "2") -> Candle:
    return Candle(datetime(2025, 1, 2, 9, minute, tzinfo=UTC), Decimal(open_), Decimal(high), Decimal(low), Decimal(close), Decimal(volume))

def test_csv_reader_sorts_and_normalizes_timezone() -> None:
    csv = StringIO("timestamp,open,high,low,close,volume\n2025-01-02T09:01:00+00:00,1.10,1.12,1.09,1.11,10\n2025-01-02T09:00:00Z,1.09,1.11,1.08,1.10,12\n")
    rows = read_ohlcv_csv(csv)
    assert len(rows) == 2 and rows[0].timestamp.minute == 0 and rows[0].timestamp.tzinfo == UTC

def test_csv_rejects_naive_timestamp() -> None:
    csv = StringIO("timestamp,open,high,low,close,volume\n2025-01-02T09:00:00,1.1,1.2,1.0,1.1,10\n")
    with pytest.raises(HistoricalDataError, match="timezone"): read_ohlcv_csv(csv)

def test_rejects_invalid_ohlc_range() -> None:
    with pytest.raises(HistoricalDataError, match="high"): make_candle(0, high="1.08")

def test_audit_counts_duplicates_and_missing_intervals() -> None:
    report = audit_history([make_candle(0), make_candle(1), make_candle(1), make_candle(4)], expected_interval_minutes=1)
    assert report.rows == 4 and report.duplicates == 1 and report.missing_intervals == 2

def test_aggregates_m1_into_m15_ohlcv() -> None:
    rows = [make_candle(0, open_="1.10", high="1.11", low="1.09", close="1.105", volume="2"), make_candle(1, open_="1.105", high="1.13", low="1.10", close="1.12", volume="3"), make_candle(14, open_="1.12", high="1.125", low="1.08", close="1.115", volume="4"), make_candle(15, open_="1.115", high="1.12", low="1.11", close="1.118", volume="1")]
    result = aggregate_candles(rows, target_minutes=15)
    assert len(result) == 2
    assert result[0].open == Decimal("1.10") and result[0].close == Decimal("1.115")
    assert result[0].high == Decimal("1.13") and result[0].low == Decimal("1.08")
    assert result[0].volume == Decimal(9)

def test_empty_audit_is_explicit() -> None:
    report = audit_history([], expected_interval_minutes=15)
    assert report.rows == 0 and report.first_timestamp is None

from pathlib import Path

from john_alpha.market_data.historical import (
    aggregate_to_timeframe,
    write_ohlcv_csv,
)


def test_aggregates_m1_to_all_requested_intraday_timeframes():
    rows = [
        make_candle(0, open_="1.10", high="1.11", low="1.09", close="1.105", volume="2"),
        make_candle(1, open_="1.105", high="1.13", low="1.10", close="1.12", volume="3"),
        make_candle(14, open_="1.12", high="1.125", low="1.08", close="1.115", volume="4"),
        make_candle(15, open_="1.115", high="1.12", low="1.11", close="1.118", volume="1"),
    ]
    for timeframe, expected_bars in (("m1", 4), ("m5", 3), ("m15", 2), ("m30", 1), ("h1", 1), ("h4", 1), ("d1", 1)):
        result = aggregate_to_timeframe(rows, timeframe=timeframe)
        assert len(result) == expected_bars


def test_weekly_and_monthly_bucket_boundaries():
    monday = Candle(datetime(2026, 3, 2, 10, 0, tzinfo=UTC), Decimal("1.1"), Decimal("1.2"), Decimal("1.0"), Decimal("1.15"), Decimal(2))
    wednesday = Candle(datetime(2026, 3, 4, 10, 0, tzinfo=UTC), Decimal("1.15"), Decimal("1.25"), Decimal("1.1"), Decimal("1.2"), Decimal(3))
    next_month = Candle(datetime(2026, 4, 1, 0, 0, tzinfo=UTC), Decimal("1.2"), Decimal("1.3"), Decimal("1.15"), Decimal("1.25"), Decimal(4))
    weekly = aggregate_to_timeframe([monday, wednesday, next_month], timeframe="w1")
    monthly = aggregate_to_timeframe([monday, wednesday, next_month], timeframe="mn1")
    assert len(weekly) == 2
    assert len(monthly) == 2
    assert weekly[0].open == Decimal("1.1")
    assert weekly[0].close == Decimal("1.2")
    assert monthly[0].volume == Decimal(5)


def test_duplicate_source_timestamps_are_rejected_during_aggregation():
    rows = [make_candle(0), make_candle(0)]
    with pytest.raises(HistoricalDataError, match="duplicate"):
        aggregate_to_timeframe(rows, timeframe="m15")


def test_csv_writer_round_trips_normalized_candles(tmp_path: Path):
    original = [make_candle(0)]
    path = write_ohlcv_csv(original, tmp_path / "nested" / "candles.csv")
    restored = read_ohlcv_csv(path)
    assert restored == original
