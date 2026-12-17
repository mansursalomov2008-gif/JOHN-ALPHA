from pathlib import Path

import pytest

from john_alpha.market_data.ingest_dukascopy import ingest_eurusd_m1


def test_ingestion_downloads_m1_and_builds_all_timeframes(tmp_path: Path):
    calls = {}

    def fake_downloader(**kwargs):
        calls.update(kwargs)
        raw_dir = Path(kwargs["output_dir"])
        raw_dir.mkdir(parents=True, exist_ok=True)
        source = raw_dir / "eurusd-m1-bid-test.csv"
        source.write_text(
            "timestamp,open,high,low,close,volume\n"
            "2026-03-02T10:00:00Z,1.1000,1.1010,1.0990,1.1005,2\n"
            "2026-03-02T10:01:00Z,1.1005,1.1020,1.1000,1.1015,3\n"
            "2026-03-02T10:14:00Z,1.1015,1.1030,1.1010,1.1025,4\n"
            "2026-03-02T10:15:00Z,1.1025,1.1040,1.1020,1.1035,5\n",
            encoding="utf-8",
        )
        return source

    result = ingest_eurusd_m1(
        start_date="2026-03-01",
        end_date="2026-03-05",
        output_dir=tmp_path / "eurusd",
        downloader=fake_downloader,
    )

    assert calls["timeframe"] == "m1"
    assert calls["price_type"] == "bid"
    assert result["production_approved"] is False
    assert set(result["timeframes"]) == {"m1", "m5", "m15", "m30", "h1", "h4", "d1", "w1", "mn1"}
    assert (tmp_path / "eurusd" / "derived" / "eurusd_m15.csv").is_file()


def test_ingestion_rejects_invalid_date_range(tmp_path: Path):
    with pytest.raises(ValueError, match="later"):
        ingest_eurusd_m1(
            start_date="2026-03-05",
            end_date="2026-03-01",
            output_dir=tmp_path,
            downloader=lambda **kwargs: tmp_path / "unused.csv",
        )


def test_ingestion_rejects_empty_download(tmp_path: Path):
    empty = tmp_path / "empty.csv"
    empty.touch()
    with pytest.raises(ValueError, match="missing or empty"):
        ingest_eurusd_m1(
            start_date="2026-03-01",
            end_date="2026-03-05",
            output_dir=tmp_path,
            downloader=lambda **kwargs: empty,
        )
