from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest

from john_alpha.fred_vintage_ingest import (
    FredVintageError,
    fetch_fred_vintage_observations,
    parse_fred_vintage_payload,
)


def test_parser_preserves_monthly_observation_vintages_and_date_precision():
    retrieved = datetime(2026, 12, 18, 10, 30, tzinfo=UTC)
    observations = parse_fred_vintage_payload(
        "CPI",
        {"observations": [
            {"date": "2026-10-01", "realtime_start": "2026-11-15", "value": "325.1"},
            {"date": "2026-10-01", "realtime_start": "2026-12-15", "value": "325.4"},
        ]},
        retrieved_at=retrieved,
    )
    assert len(observations) == 2
    assert observations[0].observation_period == "2026-10"
    assert observations[0].value == Decimal("325.1")
    assert observations[0].vintage_at == datetime(2026, 11, 15, tzinfo=UTC)
    assert observations[1].vintage_at == datetime(2026, 12, 15, tzinfo=UTC)
    assert observations[0].retrieved_at == retrieved
    assert "CPIAUCSL" in observations[0].source_name


def test_parser_normalizes_quarterly_gdp_period():
    result = parse_fred_vintage_payload(
        "REAL_GDP",
        {"observations": [
            {"date": "2026-07-01", "realtime_start": "2026-10-29", "value": "24000.5"}
        ]},
    )
    assert result[0].observation_period == "2026-Q3"


def test_parser_rejects_missing_realtime_start_instead_of_faking_vintage():
    with pytest.raises(FredVintageError, match="realtime_start"):
        parse_fred_vintage_payload(
            "CPI",
            {"observations": [{"date": "2026-10-01", "value": "325.1"}]},
        )


def test_parser_rejects_duplicate_series_period_vintage_rows():
    row = {"date": "2026-10-01", "realtime_start": "2026-11-15", "value": "325.1"}
    with pytest.raises(FredVintageError, match="дублирующую"):
        parse_fred_vintage_payload("CPI", {"observations": [row, row]})


def test_parser_skips_missing_values_and_rejects_nonfinite_values():
    result = parse_fred_vintage_payload(
        "US10Y",
        {"observations": [
            {"date": "2026-12-17", "realtime_start": "2026-12-18", "value": "."}
        ]},
    )
    assert result == []
    with pytest.raises(FredVintageError, match="NaN|бесконечное"):
        parse_fred_vintage_payload(
            "US10Y",
            {"observations": [
                {"date": "2026-12-17", "realtime_start": "2026-12-18", "value": "NaN"}
            ]},
        )


@pytest.mark.anyio
async def test_fetch_requests_fred_vintage_output_type_three():
    captured = {}

    def handler(request):
        captured.update(dict(request.url.params))
        return httpx.Response(200, json={"observations": [
            {"date": "2026-10-01", "realtime_start": "2026-11-15", "value": "325.1"}
        ]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_fred_vintage_observations(
            "CPI", "test-key", date(2026, 1, 1), date(2026, 12, 31), client=client
        )
    assert captured["output_type"] == "3"
    assert captured["series_id"] == "CPIAUCSL"
    assert captured["observation_start"] == "2026-01-01"
    assert result[0].observation_period == "2026-10"


@pytest.mark.anyio
async def test_fetch_rejects_reversed_date_range():
    with pytest.raises(ValueError, match="позже"):
        await fetch_fred_vintage_observations(
            "CPI", "test-key", date(2026, 12, 31), date(2026, 1, 1)
        )


@pytest.mark.anyio
async def test_fetch_rejects_unknown_series():
    with pytest.raises(ValueError, match="Неизвестная"):
        await fetch_fred_vintage_observations(
            "DXY", "test-key", date(2026, 1, 1), date(2026, 12, 31)
        )
