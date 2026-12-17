from datetime import UTC, datetime

import pytest

from john_alpha.market_data.timeframes import TIMEFRAME_ORDER, bucket_start, normalize_timeframe


def test_declares_full_requested_timeframe_stack():
    assert TIMEFRAME_ORDER == ("m1", "m5", "m15", "m30", "h1", "h4", "d1", "w1", "mn1")


@pytest.mark.parametrize(
    ("timeframe", "timestamp", "expected"),
    [
        ("m5", datetime(2026, 3, 2, 10, 14, tzinfo=UTC), datetime(2026, 3, 2, 10, 10, tzinfo=UTC)),
        ("m15", datetime(2026, 3, 2, 10, 14, tzinfo=UTC), datetime(2026, 3, 2, 10, 0, tzinfo=UTC)),
        ("h4", datetime(2026, 3, 2, 10, 14, tzinfo=UTC), datetime(2026, 3, 2, 8, 0, tzinfo=UTC)),
        ("d1", datetime(2026, 3, 2, 10, 14, tzinfo=UTC), datetime(2026, 3, 2, 0, 0, tzinfo=UTC)),
        ("w1", datetime(2026, 3, 4, 10, 14, tzinfo=UTC), datetime(2026, 3, 2, 0, 0, tzinfo=UTC)),
        ("mn1", datetime(2026, 3, 4, 10, 14, tzinfo=UTC), datetime(2026, 3, 1, 0, 0, tzinfo=UTC)),
    ],
)
def test_bucket_start(timeframe, timestamp, expected):
    assert bucket_start(timestamp, timeframe) == expected


def test_rejects_naive_timestamp_and_unknown_timeframe():
    with pytest.raises(ValueError, match="timezone"):
        bucket_start(datetime(2026, 1, 1, 0, 0), "m15")
    with pytest.raises(ValueError, match="unsupported"):
        normalize_timeframe("m2")
