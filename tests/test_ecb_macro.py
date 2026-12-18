from decimal import Decimal

import httpx
import pytest
from fastapi import HTTPException

from john_alpha.ecb_macro import EcbDataError, _parse_csv_series, fetch_ecb_macro_overview


def test_parse_ecb_csv_sorts_dates_and_calculates_change():
    result = _parse_csv_series(
        "ECB_DEPOSIT_RATE",
        "KEY,TIME_PERIOD,OBS_VALUE\nFM.DFR,2026-12-17,2.00\nFM.DFR,2026-12-16,1.75\n",
    )
    assert result.latest_date == "2026-12-17"
    assert result.latest_value == Decimal("2.00")
    assert result.change_from_previous == Decimal("0.25")


def test_euro_reference_rate_is_explicitly_usd_per_eur():
    result = _parse_csv_series(
        "EURUSD_REFERENCE",
        "TIME_PERIOD,OBS_VALUE\n2026-12-17,1.1700\n",
    )
    assert result.units == "USD per EUR"
    assert "не исполнимая котировка" in result.interpretation


def test_hicp_is_labeled_annual_rate_not_index():
    result = _parse_csv_series(
        "EURO_AREA_HICP_YOY",
        "TIME_PERIOD,OBS_VALUE\n2026-11,2.1\n",
    )
    assert result.units == "Percent change year over year"
    assert result.latest_value == Decimal("2.1")


def test_parser_skips_missing_and_rejects_nonfinite_values():
    result = _parse_csv_series(
        "ECB_DEPOSIT_RATE",
        "TIME_PERIOD,OBS_VALUE\n2026-12-17,.\n2026-12-16,2.0\n",
    )
    assert len(result.observations) == 1
    with pytest.raises(EcbDataError):
        _parse_csv_series("ECB_DEPOSIT_RATE", "TIME_PERIOD,OBS_VALUE\n2026-12-17,NaN\n")


def test_parser_rejects_unexpected_csv_schema():
    with pytest.raises(EcbDataError):
        _parse_csv_series("ECB_DEPOSIT_RATE", "date,value\n2026-12-17,2.0\n")


@pytest.mark.anyio
async def test_fetch_uses_three_official_series_and_returns_provenance():
    requested = []

    def handler(request):
        requested.append(request.url.path)
        return httpx.Response(
            200,
            text="TIME_PERIOD,OBS_VALUE\n2026-12-17,2.0\n2026-12-16,1.9\n",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_ecb_macro_overview(client=client)

    assert len(requested) == 3
    assert any("/EXR/" in path for path in requested)
    assert any("/HICP/" in path for path in requested)
    assert any("/FM/" in path for path in requested)
    assert result.status == "connected"
    assert result.series[0].latest_value == Decimal("2.0")


@pytest.mark.anyio
async def test_fetch_converts_upstream_errors_to_502():
    def handler(request):
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(HTTPException) as error:
            await fetch_ecb_macro_overview(client=client)
    assert error.value.status_code == 502
