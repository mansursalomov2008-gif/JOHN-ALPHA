"""Dukascopy-node historical downloader adapter."""
from __future__ import annotations

import re
import subprocess
from datetime import date
from pathlib import Path


class DukascopyDownloadError(RuntimeError):
    """External historical downloader failed."""


_ALLOWED_TIMEFRAMES = {"s1", "m1", "m5", "m15", "m30", "h1", "h4", "d1", "mn1"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def build_download_command(*, start_date: str, end_date: str,
                           timeframe: str = "m15", price_type: str = "bid",
                           output_format: str = "csv") -> list[str]:
    """Build safe npx command. end_date is exclusive."""
    for value, label in ((start_date, "start_date"), (end_date, "end_date")):
        if not _DATE_RE.fullmatch(value):
            raise ValueError(f"{label} must use YYYY-MM-DD")
        date.fromisoformat(value)
    if date.fromisoformat(end_date) <= date.fromisoformat(start_date):
        raise ValueError("end_date must be later than start_date")
    if timeframe not in _ALLOWED_TIMEFRAMES:
        raise ValueError(f"unsupported timeframe: {timeframe}")
    if price_type not in {"bid", "ask"}:
        raise ValueError("price_type must be bid or ask")
    if output_format not in {"csv", "json"}:
        raise ValueError("output_format must be csv or json")
    return ["npx", "--yes", "dukascopy-node", "-i", "eurusd",
            "-from", start_date, "-to", end_date, "-t", timeframe,
            "-p", price_type, "-f", output_format, "-v", "-dir", ".", "-r", "3", "-rp", "1000"]


def download_eurusd_history(*, start_date: str, end_date: str,
                            output_dir: str | Path = "data/raw/dukascopy",
                            timeframe: str = "m15", price_type: str = "bid",
                            runner=subprocess.run) -> Path:
    """Download EUR/USD history via dukascopy-node and return the CSV path."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    command = build_download_command(start_date=start_date, end_date=end_date,
                                     timeframe=timeframe, price_type=price_type)
    try:
        runner(command, cwd=str(output), check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise DukascopyDownloadError("npx not found: install Node.js/npm") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "no diagnostic output").strip()
        raise DukascopyDownloadError(f"Dukascopy download failed: {detail}") from exc
    candidates = sorted(output.glob(f"eurusd-{timeframe}-{price_type}-*.csv"))
    if not candidates:
        raise DukascopyDownloadError("Download returned success but CSV was not found")
    return candidates[-1]
