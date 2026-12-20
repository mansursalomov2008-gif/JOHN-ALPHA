"""Tests for market-data models and quality controls."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.main import app
from john_alpha.market_data.models import MarketQuote, ProviderState
from john_alpha.market_data.providers import provider_registry
from john_alpha.market_data.validation import is_quote_fresh, quote_age


def make_quote(**overrides: object) -> MarketQuote:
    values: dict[str, object] = {"symbol":"EUR/USD", "bid":1.08, "ask":1.0802, "timestamp":datetime(2026,1,1,tzinfo=UTC), "retrieved_at":datetime(2026,1,1,0,0,1,tzinfo=UTC), "source":"test-provider"}
    values.update(overrides)
    return MarketQuote(**values)


def test_quote_spread_and_mid() -> None:
    q=make_quote()
    assert q.spread == pytest.approx(0.0002)
    assert q.mid == pytest.approx(1.0801)


def test_rejects_inverted_market() -> None:
    with pytest.raises(ValidationError): make_quote(bid=1.081, ask=1.08)


def test_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError): make_quote(timestamp=datetime(2026,1,1))


def test_rejects_future_quote_timestamp() -> None:
    with pytest.raises(ValidationError): make_quote(timestamp=datetime(2026,1,2,tzinfo=UTC), retrieved_at=datetime(2026,1,1,tzinfo=UTC))


def test_freshness_threshold() -> None:
    q=make_quote(); now=q.timestamp+timedelta(seconds=5)
    assert quote_age(q, now=now) == timedelta(seconds=5)
    assert is_quote_fresh(q, max_age=timedelta(seconds=5), now=now)
    assert not is_quote_fresh(q, max_age=timedelta(seconds=4), now=now)


def test_unconfigured_sources_not_active() -> None:
    statuses={x.provider:x for x in provider_registry()}
    assert statuses["EURUSD-FX"].state == ProviderState.UNCONFIGURED
    assert statuses["DXY"].state == ProviderState.UNCONFIGURED
    assert "not DXY" in statuses["FRED"].notes


def test_market_data_status_endpoint() -> None:
    response=TestClient(app).get("/market-data/status")
    assert response.status_code == 200
    names={x["provider"] for x in response.json()}
    assert {"FRED", "EURUSD-FX", "DXY", "ECB"}.issubset(names)
