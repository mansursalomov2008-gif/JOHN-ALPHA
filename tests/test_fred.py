"""Offline tests for the FRED connector contract."""
from datetime import date

import pytest

from john_alpha.market_data.fred import FredAPIError, FredClient, FredObservation


def test_fred_requires_api_key() -> None:
    with pytest.raises(FredAPIError, match="FRED_API_KEY"):
        FredClient(api_key=None).get_observations("DGS10")


def test_fred_rejects_invalid_date_range() -> None:
    client = FredClient(api_key="test-key")
    with pytest.raises(ValueError, match="observation_start"):
        client.get_observations("DGS10", observation_start=date(2025, 2, 1), observation_end=date(2025, 1, 1))


def test_fred_rejects_invalid_limit() -> None:
    with pytest.raises(ValueError, match="limit"):
        FredClient(api_key="test-key").get_observations("DGS10", limit=0)


def test_fred_observation_preserves_missing_value_and_realtime_dates() -> None:
    item = FredObservation(
        series_id="DGS10",
        observation_date="2025-01-02",
        value=None,
        realtime_start="2025-01-03",
        realtime_end="9999-12-31",
    )
    assert item.value is None
    assert item.observation_date == date(2025, 1, 2)
    assert item.realtime_start == date(2025, 1, 3)
