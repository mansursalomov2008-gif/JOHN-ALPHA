from pathlib import Path

from john_alpha.market_data.build_timeframes import build_timeframe_dataset


def test_builds_all_nine_timeframe_csv_files(tmp_path: Path):
    source = tmp_path / "eurusd_m1.csv"
    source.write_text(
        "timestamp,open,high,low,close,volume\\n"
        "2026-03-02T10:00:00Z,1.1000,1.1010,1.0990,1.1005,2\\n"
        "2026-03-02T10:01:00Z,1.1005,1.1020,1.1000,1.1015,3\\n"
        "2026-03-02T10:14:00Z,1.1015,1.1030,1.1010,1.1025,4\\n"
        "2026-03-02T10:15:00Z,1.1025,1.1040,1.1020,1.1035,5\\n",
        encoding="utf-8",
    )
    output = tmp_path / "derived"
    manifest = build_timeframe_dataset(source, output)

    expected = {"m1", "m5", "m15", "m30", "h1", "h4", "d1", "w1", "mn1"}
    assert set(manifest) == expected
    assert {p.stem.removeprefix("eurusd_") for p in output.glob("*.csv")} == expected
    assert manifest["m1"]["bars"] == 4
    assert manifest["m15"]["bars"] == 2
    assert manifest["m1"]["status"] == "needs_fx_calendar_review"
