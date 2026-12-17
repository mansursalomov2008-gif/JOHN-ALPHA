"""Build derived EUR/USD timeframe CSVs from a validated M1 source file."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from john_alpha.market_data.historical import (
    aggregate_to_timeframe,
    audit_history,
    read_ohlcv_csv,
    write_ohlcv_csv,
)
from john_alpha.market_data.timeframes import TIMEFRAME_ORDER


def build_timeframe_dataset(source: Path, output_dir: Path) -> dict[str, dict[str, object]]:
    """Write M1 and derived M5..MN1 files; return a compact audit manifest."""
    source_candles = read_ohlcv_csv(source)
    if not source_candles:
        raise ValueError("source M1 file contains no candles")

    m1_audit = audit_history(source_candles, expected_interval_minutes=1)
    manifest: dict[str, dict[str, object]] = {}
    for timeframe in TIMEFRAME_ORDER:
        candles = (
            source_candles
            if timeframe == "m1"
            else aggregate_to_timeframe(source_candles, timeframe=timeframe)
        )
        target = output_dir / f"eurusd_{timeframe}.csv"
        write_ohlcv_csv(candles, target)
        manifest[timeframe] = {
            "file": target.name,
            "bars": len(candles),
            "first_timestamp_utc": candles[0].timestamp.isoformat(),
            "last_timestamp_utc": candles[-1].timestamp.isoformat(),
            "source_m1_duplicates": m1_audit.duplicates,
            "source_m1_missing_raw_minutes": m1_audit.missing_intervals,
            "status": "needs_fx_calendar_review",
        }
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Построение свечей EUR/USD из исходной истории M1"
    )
    parser.add_argument("source_m1", type=Path, help="Исходный CSV M1")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("data/derived/eurusd")
    )
    parser.add_argument("--manifest", type=Path, help="Путь для JSON-манифеста")
    args = parser.parse_args()

    manifest = build_timeframe_dataset(args.source_m1, args.output_dir)
    rendered = json.dumps(manifest, ensure_ascii=False, indent=2)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(rendered + "\\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
