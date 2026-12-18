from decimal import Decimal

import httpx
import pytest
from fastapi import HTTPException

from john_alpha.fred_macro import (
    FredDataError,
    _parse_series,
    fetch_fred_macro_overview,
)


def test_parse_series_sorts_dates_and_skips_missing_values():
    result = _parse_series("US10Y", {"observations": [
        {"date": "2026-12-17", "value": "4.12"},
        {"date": "2026-12-16", "value": "."},
        {"date": "2026-12-15", "value": "4.08"},
    ]})
    assert result.latest_date == "2026-12-17"
    assert result.latest_value == Decimal("4.12")
    assert result.change_from_previous == Decimal("0.04")
    assert len(result.observations) == 2


def test_broad_dollar_series_is_not_mislabeled_as_dxy():
    result = _parse_series("USD_BROAD", {"observations": [
        {"date": "2026-12-17", "value": "120.1"},
    ]})
    assert result.series_id == "DTWEXBGS"
    assert "широкий" in result.label.lower()
    assert result.series_id != "DXY"


def test_parse_rejects_invalid_numeric_values():
    with pytest.raises(FredDataError):
        _parse_series("US10Y", {"observations": [{"date": "2026-12-17", "value": "bad"}]})


def test_parse_rejects_missing_observations_array():
    with pytest.raises(FredDataError):
        _parse_series("US10Y", {})


@pytest.mark.anyio
async def test_fetch_requires_api_key():
    with pytest.raises(HTTPException) as error:
        await fetch_fred_macro_overview(api_key="")
    assert error.value.status_code == 503


@pytest.mark.anyio
async def test_fetch_uses_fred_series_and_returns_provenance():
    requested = []

    def handler(request):
        requested.append(request.url.params["series_id"])
        series_id = request.url.params["series_id"]
        return httpx.Response(200, json={"observations": [
            {"date": "2026-12-17", "value": "100"},
            {"date": "2026-12-16", "value": "99"},
        ]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_fred_macro_overview("test-key", client=client)

    assert len(requested) == 5
    assert "DGS10" in requested
    assert "DTWEXBGS" in requested
    assert result.status == "connected"
    assert result.series[0].latest_value == Decimal("100")
    assert any("не является индексом DXY" in item for item in result.caveats)


@pytest.mark.anyio
async def test_fetch_converts_upstream_http_error_to_502():
    def handler(request):
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(HTTPException) as error:
            await fetch_fred_macro_overview("test-key", client=client)
    assert error.value.status_code == 502


def test_cpi_year_over_year_uses_same_month_previous_year():
    observations = []
    for month in range(1, 14):
        year = 2025 if month <= 12 else 2026
        month_number = month if month <= 12 else 1
        value = "100" if month <= 12 else "103"
        observations.append({"date": f"{year:04d}-{month_number:02d}-01", "value": value})
    result = _parse_series("CPI", {"observations": observations})
    assert result.yoy_base_date == "2025-01-01"
    assert result.yoy_change_percent == Decimal("3.00")


def test_gdp_year_over_year_is_not_assumed_without_same_quarter_prior_year():
    result = _parse_series("REAL_GDP", {"observations": [
        {"date": "2026-10-01", "value": "110"},
        {"date": "2026-07-01", "value": "108"},
        {"date": "2026-04-01", "value": "106"},
        {"date": "2026-01-01", "value": "104"},
        {"date": "2025-10-01", "value": "100"},
    ]})
    assert result.yoy_change_percent == Decimal("10.0")
    assert result.yoy_base_date == "2025-10-01"
