from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.market_reaction import MarketReactionRequest, measure_market_reaction


def request(**overrides):
    values = {
        "event_id": "US-CPI-2026-12",
        "symbol": "eurusd",
        "event_time_utc": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "observation_time_utc": datetime(2026, 12, 18, 13, 35, tzinfo=UTC),
        "price_before": Decimal("1.1700"),
        "price_after": Decimal("1.1683"),
        "observation_window_minutes": 15,
        "quote_convention": "EUR per USD? no — USD per EUR, bid mid-price",
    }
    values.update(overrides)
    return MarketReactionRequest(**values)


def test_measures_decline_and_percentage_change():
    result = measure_market_reaction(request())
    assert result.symbol == "EURUSD"
    assert result.absolute_change == Decimal("-0.0017")
    assert result.percentage_change.quantize(Decimal("0.0001")) == Decimal("-0.1453")
    assert result.observed_direction == "down"


def test_measures_rise():
    result = measure_market_reaction(request(price_after=Decimal("1.1710")))
    assert result.observed_direction == "up"
    assert result.absolute_change == Decimal("0.0010")


def test_unchanged_price():
    result = measure_market_reaction(request(price_after=Decimal("1.1700")))
    assert result.observed_direction == "unchanged"


def test_rejects_naive_timestamp():
    with pytest.raises(ValidationError):
        request(event_time_utc=datetime(2026, 12, 18, 13, 30))


def test_observation_must_follow_event():
    with pytest.raises(ValidationError):
        request(observation_time_utc=datetime(2026, 12, 18, 13, 29, tzinfo=UTC))


def test_observation_must_be_inside_window():
    with pytest.raises(ValidationError):
        request(observation_time_utc=datetime(2026, 12, 18, 14, 0, tzinfo=UTC))


def test_prices_must_be_positive():
    with pytest.raises(ValidationError):
        request(price_before=Decimal("0"))


def test_elapsed_time_and_limitations_are_reported():
    result = measure_market_reaction(request())
    assert result.elapsed_minutes == Decimal("5")
    assert any("не доказывает" in item for item in result.limitations)
