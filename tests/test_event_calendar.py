from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.event_calendar import (
    EconomicEvent,
    EventRiskRequest,
    assess_event_risk,
    calendar_source_catalog,
)


def event(**overrides):
    values = {
        "event_id": "US-CPI-2026-12",
        "title": "Индекс потребительских цен США",
        "country_code": "US",
        "currencies": ["USD"],
        "category": "inflation",
        "scheduled_at": datetime(2026, 12, 18, 13, 30, tzinfo=UTC),
        "importance": "high",
        "source_name": "BLS",
        "source_url": "https://www.bls.gov/schedule/",
        "forecast": None,
        "actual": None,
        "previous": None,
    }
    values.update(overrides)
    return EconomicEvent(**values)


def test_event_requires_timezone():
    with pytest.raises(ValidationError):
        event(scheduled_at=datetime(2026, 12, 18, 13, 30))


def test_event_normalizes_timezone_and_currency():
    item = event(
        scheduled_at=datetime.fromisoformat("2026-12-18T08:30:00-05:00"),
        currencies=["usd", "USD"],
    )
    assert item.scheduled_at == datetime(2026, 12, 18, 13, 30, tzinfo=UTC)
    assert item.currencies == ["USD"]


def test_rejects_non_http_source():
    with pytest.raises(ValidationError):
        event(source_url="javascript:alert(1)")


def test_high_importance_event_activates_configured_window():
    result = assess_event_risk(EventRiskRequest(
        events=[event()],
        now_utc=datetime(2026, 12, 18, 13, 0, tzinfo=UTC),
        affected_currencies=["USD", "EUR"],
        minutes_before=60,
        minutes_after=30,
    ))
    assert result.status == "EVENT_RISK"
    assert result.active_risk_windows == 1
    assert result.events[0].minutes_until_event == Decimal("30")
    assert result.events[0].matched_currencies == ["USD"]


def test_event_outside_window_is_not_active():
    result = assess_event_risk(EventRiskRequest(
        events=[event()],
        now_utc=datetime(2026, 12, 18, 11, 0, tzinfo=UTC),
        minutes_before=60,
    ))
    assert result.status == "NO_MATCHING_EVENTS"
    assert result.events_in_scope == 1
    assert result.active_risk_windows == 0


def test_currency_and_importance_filters_apply():
    result = assess_event_risk(EventRiskRequest(
        events=[event(importance="medium")],
        now_utc=datetime(2026, 12, 18, 13, 0, tzinfo=UTC),
        affected_currencies=["EUR"],
        minimum_importance="high",
    ))
    assert result.events == []
    assert result.status == "NO_MATCHING_EVENTS"


def test_cancelled_and_postponed_events_are_excluded():
    result = assess_event_risk(EventRiskRequest(
        events=[event(status="cancelled"), event(event_id="x", status="postponed")],
        now_utc=datetime(2026, 12, 18, 13, 0, tzinfo=UTC),
    ))
    assert result.events == []


def test_source_catalog_is_reference_only():
    sources = calendar_source_catalog()
    assert {item["source_id"] for item in sources} == {"BLS", "BEA", "FED", "ECB"}
    assert all(item["status"] == "REFERENCE_ONLY" for item in sources)
