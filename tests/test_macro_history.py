from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.macro_history import MacroObservation, MacroObservationBatch


def observation(**overrides):
    values = {
        "series_id": "US_CPI",
        "observation_period": "2026-11",
        "value": "326.123",
        "unit": "index",
        "source_name": "BLS",
        "source_url": "https://www.bls.gov/",
        "vintage_at": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "retrieved_at": datetime(2026, 12, 18, 14, 0, tzinfo=UTC),
    }
    values.update(overrides)
    return MacroObservation(**values)


def test_normalizes_series_and_retains_vintage():
    item = observation(series_id=" us_cpi ")
    assert item.series_id == "US_CPI"
    assert item.vintage_at.tzinfo == UTC


@pytest.mark.parametrize("period", ["2026-11", "2026-Q4", "2026-11-18"])
def test_accepts_month_quarter_and_daily_periods(period):
    assert observation(observation_period=period).observation_period == period


@pytest.mark.parametrize("period", ["Nov-2026", "2026-13", "2026-Q5", "2026-1"])
def test_rejects_ambiguous_periods(period):
    with pytest.raises(ValidationError):
        observation(observation_period=period)


def test_rejects_naive_vintage_timestamp():
    with pytest.raises(ValidationError, match="часовой пояс"):
        observation(vintage_at=datetime(2026, 12, 18))


def test_rejects_nonfinite_values():
    with pytest.raises(ValidationError):
        observation(value=Decimal("NaN"))


def test_batch_rejects_duplicate_vintage_identity():
    item = observation()
    with pytest.raises(ValidationError, match="повторяющиеся"):
        MacroObservationBatch(observations=[item, item])


def test_different_vintages_are_preserved_in_one_batch():
    first = observation()
    second = observation(
        value="326.2",
        vintage_at=datetime(2026, 12, 19, 13, 30, tzinfo=UTC),
    )
    batch = MacroObservationBatch(observations=[first, second])
    assert len(batch.observations) == 2


def test_rejects_non_http_source_url():
    with pytest.raises(ValidationError):
        observation(source_url="file:///tmp/data.csv")
