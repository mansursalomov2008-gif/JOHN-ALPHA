from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.event_calendar import EconomicEvent
from john_alpha.event_intelligence import EventIntelligenceRequest, analyze_event_surprise


def released_event(**overrides):
    values = {
        "event_id": "US-CPI-2026-12",
        "title": "CPI США",
        "country_code": "US",
        "currencies": ["USD"],
        "category": "inflation",
        "scheduled_at": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "importance": "high",
        "status": "released",
        "source_name": "Verified calendar provider",
        "source_url": "https://example.com/source",
        "actual": Decimal("3.2"),
        "forecast": Decimal("3.0"),
        "previous": Decimal("3.1"),
        "unit": "%",
        "release_period": "2026-11",
    }
    values.update(overrides)
    return EconomicEvent(**values)


def test_positive_surprise_is_classified_without_market_direction():
    result = analyze_event_surprise(EventIntelligenceRequest(event=released_event()))
    assert result.surprise == Decimal("0.2")
    assert result.surprise_class == "above_consensus"
    assert result.market_direction == "NOT_DETERMINED"


def test_negative_surprise():
    result = analyze_event_surprise(EventIntelligenceRequest(
        event=released_event(actual=Decimal("2.8"))
    ))
    assert result.surprise == Decimal("-0.2")
    assert result.surprise_class == "below_consensus"


def test_in_line_surprise():
    result = analyze_event_surprise(EventIntelligenceRequest(
        event=released_event(actual=Decimal("3.0"))
    ))
    assert result.surprise == Decimal("0")
    assert result.surprise_class == "in_line"


@pytest.mark.parametrize("field", ["actual", "forecast"])
def test_missing_actual_or_forecast_is_rejected(field):
    with pytest.raises(ValidationError):
        EventIntelligenceRequest(event=released_event(**{field: None}))


def test_scheduled_event_cannot_be_analyzed():
    with pytest.raises(ValidationError):
        EventIntelligenceRequest(event=released_event(status="scheduled"))


def test_previous_and_provenance_are_preserved():
    result = analyze_event_surprise(EventIntelligenceRequest(event=released_event()))
    assert result.previous == Decimal("3.1")
    assert result.source_name == "Verified calendar provider"
    assert result.unit == "%"
