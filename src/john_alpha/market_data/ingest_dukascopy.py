"""Explicit EUR/USD M1 ingestion workflow using the research Dukascopy adapter."""
from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

from john_alpha.market_data.build_timeframes import build_timeframe_dataset
from john_alpha.market_data.dukascopy import download_eurusd_history


def ingest_eurusd_m1(
    *,
    start_date: str,
    end_date: str,
    output_dir: Path,
    downloader: Callable[..., Path] = download_eurusd_history,
) -> dict[str, object]:
    """Download one M1 Bid source file and build derived timeframe datasets.

    This workflow deliberately does not mark data production-approved:
    provider terms, price basis, coverage and FX session calendar still need
    independent review.
    """
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end <= start:
        raise ValueError("end_date must be later than start_date")

    raw_dir = output_dir / "raw"
    derived_dir = output_dir / "derived"
    raw_dir.mkdir(parents=True, exist_ok=True)

    source_file = downloader(
        start_date=start_date,
        end_date=end_date,
        output_dir=raw_dir,
        timeframe="m1",
        price_type="bid",
    )
    if not source_file.is_file() or source_file.stat().st_size == 0:
        raise ValueError("downloaded M1 source file is missing or empty")

    manifest = build_timeframe_dataset(source_file, derived_dir)
    return {
        "instrument": "EUR/USD",
        "provider": "Dukascopy-node research adapter",
        "price_basis": "bid",
        "requested_start_date": start_date,
        "requested_end_date_exclusive": end_date,
        "raw_source_file": str(source_file),
        "derived_directory": str(derived_dir),
        "timeframes": manifest,
        "production_approved": False,
        "approval_blockers": [
            "review provider terms and commercial usage rights",
            "validate downloaded CSV schema and price basis",
            "validate coverage and missing intervals against FX sessions",
            "apply broker/provider rollover, DST and holiday calendar",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Загрузка EUR/USD M1 и построение всех таймфреймов JOHN ALPHA"
    )
    parser.add_argument("--from", dest="start_date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--to", dest="end_date", required=True, help="YYYY-MM-DD, не включая дату")
    parser.add_argument("--output-dir", type=Path, default=Path("data/eurusd"))
    parser.add_argument("--manifest", type=Path, help="Путь итогового JSON-отчёта")
    args = parser.parse_args()

    result = ingest_eurusd_m1(
        start_date=args.start_date,
        end_date=args.end_date,
        output_dir=args.output_dir,
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
