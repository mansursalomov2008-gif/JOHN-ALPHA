"""Resource ownership tests for historical CSV ingestion."""

from io import StringIO

from john_alpha.market_data.historical import read_ohlcv_csv


CSV_DATA = (
    "timestamp,open,high,low,close,volume\n"
    "2025-01-02T09:00:00Z,1.09,1.11,1.08,1.10,12\n"
)


def test_reader_does_not_close_caller_owned_stream() -> None:
    stream = StringIO(CSV_DATA)

    candles = read_ohlcv_csv(stream)

    assert len(candles) == 1
    assert not stream.closed


def test_reader_closes_path_owned_file(tmp_path) -> None:
    path = tmp_path / "candles.csv"
    path.write_text(CSV_DATA, encoding="utf-8")

    candles = read_ohlcv_csv(path)

    assert len(candles) == 1
