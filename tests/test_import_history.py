"""Tests for the historical-file audit command."""
from pathlib import Path

from john_alpha.market_data.import_history import audit_file


def test_audit_file_emits_explicit_unverified_calendar_status(tmp_path: Path) -> None:
    source = tmp_path / "eurusd.csv"
    source.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2025-01-02T09:00:00Z,1.10,1.12,1.09,1.11,2\n"
        "2025-01-02T09:15:00Z,1.11,1.13,1.10,1.12,3\n",
        encoding="utf-8",
    )
    report = audit_file(source, 15)
    assert report["instrument"] == "EUR/USD"
    assert report["rows"] == 2
    assert report["duplicates"] == 0
    assert report["missing_intervals_raw"] == 0
    assert report["status"] == "needs_calendar_review"
    assert "weekends" in report["note"]
