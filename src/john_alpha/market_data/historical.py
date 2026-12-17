"""Provider-neutral historical OHLCV validation and aggregation."""
from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, TextIO

class HistoricalDataError(ValueError):
    """Malformed or inconsistent historical market data."""

@dataclass(frozen=True, slots=True)
class Candle:
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise HistoricalDataError("timestamp must include a timezone")
        object.__setattr__(self, "timestamp", self.timestamp.astimezone(UTC))
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise HistoricalDataError("OHLC prices must be positive")
        if self.volume < 0:
            raise HistoricalDataError("volume cannot be negative")
        if self.high < max(self.open, self.close, self.low):
            raise HistoricalDataError("high must be >= open, close and low")
        if self.low > min(self.open, self.close, self.high):
            raise HistoricalDataError("low must be <= open, close and high")

@dataclass(frozen=True, slots=True)
class HistoryAudit:
    rows: int
    duplicates: int
    missing_intervals: int
    first_timestamp: datetime | None
    last_timestamp: datetime | None
    expected_interval_minutes: int

def _decimal(value: str, field: str, row_number: int) -> Decimal:
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError) as exc:
        raise HistoricalDataError(f"invalid {field} at CSV row {row_number}") from exc
    if not result.is_finite():
        raise HistoricalDataError(f"non-finite {field} at CSV row {row_number}")
    return result

def read_ohlcv_csv(source: str | Path | TextIO) -> list[Candle]:
    """Read CSV columns timestamp,open,high,low,close,volume; timestamps require timezone."""
    close_after = isinstance(source, (str, Path))
    handle = Path(source).open("r", encoding="utf-8-sig", newline="") if close_after else source
    try:
        reader = csv.DictReader(handle)
        required = {"timestamp", "open", "high", "low", "close", "volume"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise HistoricalDataError("CSV must contain timestamp,open,high,low,close,volume")
        result: list[Candle] = []
        for row_number, row in enumerate(reader, start=2):
            raw_timestamp = (row["timestamp"] or "").strip()
            try:
                if raw_timestamp.isdigit():
                    timestamp = datetime.fromtimestamp(int(raw_timestamp) / 1000, tz=UTC)
                else:
                    timestamp = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
            except (TypeError, ValueError, OverflowError, OSError) as exc:
                raise HistoricalDataError(f"invalid timestamp at CSV row {row_number}") from exc
            result.append(Candle(timestamp, _decimal(row["open"], "open", row_number),
                _decimal(row["high"], "high", row_number), _decimal(row["low"], "low", row_number),
                _decimal(row["close"], "close", row_number), _decimal(row["volume"], "volume", row_number)))
        return sorted(result, key=lambda item: item.timestamp)
    finally:
        if close_after:
            handle.close()

def audit_history(candles: Iterable[Candle], *, expected_interval_minutes: int) -> HistoryAudit:
    """Count duplicates and missing bars; never silently fill historical gaps."""
    if expected_interval_minutes <= 0:
        raise ValueError("expected_interval_minutes must be positive")
    ordered = sorted(candles, key=lambda item: item.timestamp)
    unique = sorted({item.timestamp for item in ordered})
    step = timedelta(minutes=expected_interval_minutes)
    missing = sum(max(0, int((b - a) / step) - 1) for a, b in zip(unique, unique[1:]))
    return HistoryAudit(len(ordered), len(ordered) - len(unique), missing,
        unique[0] if unique else None, unique[-1] if unique else None, expected_interval_minutes)

def aggregate_candles(candles: Iterable[Candle], *, target_minutes: int) -> list[Candle]:
    """Aggregate lower-timeframe bars into UTC-aligned candles (e.g. M1 to M15)."""
    if target_minutes <= 0:
        raise ValueError("target_minutes must be positive")
    buckets: dict[datetime, list[Candle]] = {}
    for item in sorted(candles, key=lambda value: value.timestamp):
        minute = item.timestamp.hour * 60 + item.timestamp.minute
        bucket_minute = (minute // target_minutes) * target_minutes
        bucket = item.timestamp.replace(hour=bucket_minute // 60, minute=bucket_minute % 60, second=0, microsecond=0)
        buckets.setdefault(bucket, []).append(item)
    output: list[Candle] = []
    for timestamp, group in sorted(buckets.items()):
        group.sort(key=lambda value: value.timestamp)
        output.append(Candle(timestamp, group[0].open, max(x.high for x in group),
            min(x.low for x in group), group[-1].close, sum((x.volume for x in group), Decimal("0"))))
    return output
