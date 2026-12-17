"""Command-line import and audit for provider-normalized EUR/USD OHLCV CSV files."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from john_alpha.market_data.historical import audit_history, read_ohlcv_csv


def audit_file(path: Path, interval_minutes: int) -> dict[str, object]:
    candles = read_ohlcv_csv(path)
    report = audit_history(candles, expected_interval_minutes=interval_minutes)
    first = report.first_timestamp
    last = report.last_timestamp
    return {
        "file": path.name,
        "instrument": "EUR/USD",
        "timeframe_minutes": interval_minutes,
        "rows": report.rows,
        "duplicates": report.duplicates,
        "missing_intervals_raw": report.missing_intervals,
        "first_timestamp_utc": first.isoformat() if first else None,
        "last_timestamp_utc": last.isoformat() if last else None,
        "audited_at_utc": datetime.now(UTC).isoformat(),
        "coverage_years_approx": round((last - first).total_seconds() / (365.2425 * 86400), 3) if first and last else 0,
        "status": "needs_calendar_review" if report.rows else "empty",
        "note": "Raw interval gaps include weekends and holidays until a forex-session calendar is applied.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Аудит исторических данных EUR/USD")
    parser.add_argument("csv_file", type=Path, help="CSV: timestamp,open,high,low,close,volume")
    parser.add_argument("--interval", type=int, default=15, help="Таймфрейм в минутах; по умолчанию 15")
    parser.add_argument("--report", type=Path, help="Путь для JSON-отчёта")
    args = parser.parse_args()
    result = audit_file(args.csv_file, args.interval)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        args.report.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
