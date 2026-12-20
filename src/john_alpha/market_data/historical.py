"""Provider-neutral historical OHLCV validation and aggregation."""
from __future__ import annotations

import csv
from collections.abc import Iterable
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from pathlib import Path
from typing import TextIO

from john_alpha.market_data.timeframes import bucket_start, normalize_timeframe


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
    """Read timestamp,open,high,low,close,volume CSV; timestamps require timezone."""
    context = (
        Path(source).open("r", encoding="utf-8-sig", newline="")
        if isinstance(source, (str, Path))
        else nullcontext(source)
    )
    with context as handle:
        reader = csv.DictReader(handle)
        required = {"timestamp", "open", "high", "low", "close", "volume"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise HistoricalDataError(
                "CSV must contain timestamp,open,high,low,close,volume"
            )
        result: list[Candle] = []
        for row_number, row in enumerate(reader, start=2):
            raw_timestamp = (row["timestamp"] or "").strip()
            try:
                if raw_timestamp.isdigit():
                    timestamp = datetime.fromtimestamp(int(raw_timestamp) / 1000, tz=UTC)
                else:
                    timestamp = datetime.fromisoformat(raw_timestamp)
            except (TypeError, ValueError, OverflowError, OSError) as exc:
                raise HistoricalDataError(
                    f"invalid timestamp at CSV row {row_number}"
                ) from exc
            result.append(
                Candle(
                    timestamp,
                    _decimal(row["open"], "open", row_number),
                    _decimal(row["high"], "high", row_number),
                    _decimal(row["low"], "low", row_number),
                    _decimal(row["close"], "close", row_number),
                    _decimal(row["volume"], "volume", row_number),
                )
            )
        return sorted(result, key=lambda item: item.timestamp)


def write_ohlcv_csv(candles: Iterable[Candle], destination: str | Path) -> Path:
    """Write normalized candles in a deterministic UTC CSV format."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(candles, key=lambda item: item.timestamp)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp", "open", "high", "low", "close", "volume"])
        for candle in ordered:
            writer.writerow(
                [
                    candle.timestamp.isoformat().replace("+00:00", "Z"),
                    str(candle.open),
                    str(candle.high),
                    str(candle.low),
                    str(candle.close),
                    str(candle.volume),
                ]
            )
    return path


def audit_history(candles: Iterable[Candle], *, expected_interval_minutes: int) -> HistoryAudit:
    """Count duplicates and missing raw intervals; never silently fill historical gaps."""
    if expected_interval_minutes <= 0:
        raise ValueError("expected_interval_minutes must be positive")
    ordered = sorted(candles, key=lambda item: item.timestamp)
    unique = sorted({item.timestamp for item in ordered})
    step = timedelta(minutes=expected_interval_minutes)
    missing = sum(max(0, int((b - a) / step) - 1) for a, b in pairwise(unique))
    return HistoryAudit(
        len(ordered),
        len(ordered) - len(unique),
        missing,
        unique[0] if unique else None,
        unique[-1] if unique else None,
        expected_interval_minutes,
    )


def aggregate_to_timeframe(candles: Iterable[Candle], *, timeframe: str) -> list[Candle]:
    """Aggregate lower-resolution bars into a UTC-calendar timeframe.

    The function does not synthesize missing bars or apply a broker-specific FX
    rollover. D1/W1/MN1 therefore use UTC calendar boundaries until a validated
    FX session calendar is configured.
    """
    target = normalize_timeframe(timeframe)
    buckets: dict[datetime, list[Candle]] = {}
    for candle in sorted(candles, key=lambda item: item.timestamp):
        bucket = bucket_start(candle.timestamp, target)
        buckets.setdefault(bucket, []).append(candle)

    output: list[Candle] = []
    for timestamp, group in sorted(buckets.items()):
        group.sort(key=lambda item: item.timestamp)
        if any(
            left.timestamp == right.timestamp
            for left, right in pairwise(group)
        ):
            raise HistoricalDataError(
                f"duplicate source candle timestamp in {target} bucket {timestamp.isoformat()}"
            )
        output.append(
            Candle(
                timestamp,
                group[0].open,
                max(item.high for item in group),
                min(item.low for item in group),
                group[-1].close,
                sum((item.volume for item in group), Decimal(0)),
            )
        )
    return output


def aggregate_candles(candles: Iterable[Candle], *, target_minutes: int) -> list[Candle]:
    """Backward-compatible minute-based aggregation helper."""
    if target_minutes <= 0:
        raise ValueError("target_minutes must be positive")
    minute_timeframes = {
        1: "m1",
        5: "m5",
        15: "m15",
        30: "m30",
        60: "h1",
        240: "h4",
        1440: "d1",
    }
    timeframe = minute_timeframes.get(target_minutes)
    if timeframe is None:
        raise ValueError(f"unsupported target_minutes: {target_minutes}")
    return aggregate_to_timeframe(candles, timeframe=timeframe)
