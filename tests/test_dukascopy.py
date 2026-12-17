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
