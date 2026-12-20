import pytest

from john_alpha.market_data.dukascopy import build_download_command


def test_builds_eurusd_m15_bid_command():
    cmd = build_download_command(start_date="2016-01-01", end_date="2026-01-01")
    assert cmd[:3] == ["npx", "--yes", "dukascopy-node"]
    assert cmd[cmd.index("-i") + 1] == "eurusd"
    assert cmd[cmd.index("-t") + 1] == "m15"


@pytest.mark.parametrize("start,end", [
    ("2026-01-01", "2025-01-01"),
    ("2026-01-01", "2026-01-01"),
    ("bad-date", "2026-01-01"),
])
def test_rejects_invalid_dates(start, end):
    with pytest.raises(ValueError):
        build_download_command(start_date=start, end_date=end)


def test_rejects_bad_timeframe_and_price_type():
    with pytest.raises(ValueError):
        build_download_command(start_date="2020-01-01", end_date="2021-01-01", timeframe="m2")
    with pytest.raises(ValueError):
        build_download_command(start_date="2020-01-01", end_date="2021-01-01", price_type="mid")



def test_command_writes_csv_to_requested_working_directory_and_retries():
    cmd = build_download_command(
        start_date="2026-01-05",
        end_date="2026-01-06",
        timeframe="m1",
        price_type="bid",
    )
    assert cmd[cmd.index("-dir") + 1] == "."
    assert cmd[cmd.index("-r") + 1] == "3"
    assert cmd[cmd.index("-rp") + 1] == "1000"
    assert cmd[cmd.index("-v") ] == "-v"



def test_downloader_finds_csv_in_output_directory(tmp_path):
    from john_alpha.market_data.dukascopy import download_eurusd_history

    def fake_runner(command, *, cwd, check, capture_output, text):
        assert cwd == str(tmp_path)
        assert check is True
        (tmp_path / "eurusd-m1-bid-2026-01-05-2026-01-06.csv").write_text(
            "timestamp,open,high,low,close,volume\\n",
            encoding="utf-8",
        )

    result = download_eurusd_history(
        start_date="2026-01-05",
        end_date="2026-01-06",
        output_dir=tmp_path,
        timeframe="m1",
        price_type="bid",
        runner=fake_runner,
    )
    assert result.name == "eurusd-m1-bid-2026-01-05-2026-01-06.csv"
