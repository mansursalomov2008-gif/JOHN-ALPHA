from datetime import UTC, datetime
from decimal import Decimal

from john_alpha.ecb_macro import EcbMacroOverview
from john_alpha.fred_macro import FredMacroOverview
from john_alpha.macro_comparison import build_transatlantic_macro_overview


def test_computes_us_minus_euro_area_policy_and_inflation_spreads():
    fred = FredMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "connected",
        "series": [
            {"key": "FED_FUNDS", "series_id": "FEDFUNDS", "label": "Fed Funds",
             "frequency": "Monthly", "units": "Percent", "observations": [],
             "latest_value": "3.5", "latest_date": "2026-11-01", "change_from_previous": "0.0"},
            {"key": "CPI", "series_id": "CPIAUCSL", "label": "US CPI",
             "frequency": "Monthly", "units": "Index", "observations": [],
             "latest_value": "300", "latest_date": "2026-11-01", "change_from_previous": "1",
             "yoy_change_percent": "2.8", "yoy_base_date": "2025-11-01"},
        ],
        "caveats": [],
    })
    ecb = EcbMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "connected",
        "series": [
            {"key": "ECB_DEPOSIT_RATE", "flow": "FM", "series_key": "D.U2.EUR.4F.KR.DFR.LEV",
             "label": "ECB deposit rate", "frequency": "Daily", "units": "Percent per annum",
             "source": "ECB", "interpretation": "Policy rate", "observations": [],
             "latest_value": "2.0", "latest_date": "2026-12-17", "change_from_previous": "0"},
            {"key": "EURO_AREA_HICP_YOY", "flow": "HICP", "series_key": "M.U2.N.000000.4D0.ANR",
             "label": "Euro HICP", "frequency": "Monthly", "units": "Percent change year over year",
             "source": "Eurostat", "interpretation": "HICP", "observations": [],
             "latest_value": "2.1", "latest_date": "2026-11", "change_from_previous": "0.1"},
        ],
        "caveats": [],
    })

    result = build_transatlantic_macro_overview(fred, ecb)
    assert result.status == "complete"
    assert result.differentials[0].united_states_minus_euro_area == Decimal("1.5")
    assert result.differentials[1].united_states_minus_euro_area == Decimal("0.7")


def test_missing_source_data_returns_partial_not_fabricated_spreads():
    fred = FredMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "partial", "series": [], "caveats": [],
    })
    ecb = EcbMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "partial", "series": [], "caveats": [],
    })
    result = build_transatlantic_macro_overview(fred, ecb)
    assert result.status == "partial"
    assert all(item.united_states_minus_euro_area is None for item in result.differentials)


def test_transatlantic_api_endpoint_uses_both_provider_snapshots(monkeypatch):
    from fastapi.testclient import TestClient
    import john_alpha.main as main

    fred = FredMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "connected", "series": [
            {"key": "FED_FUNDS", "series_id": "FEDFUNDS", "label": "Fed Funds",
             "frequency": "Monthly", "units": "Percent", "observations": [],
             "latest_value": "3.5", "latest_date": "2026-11-01", "change_from_previous": "0"},
            {"key": "CPI", "series_id": "CPIAUCSL", "label": "US CPI",
             "frequency": "Monthly", "units": "Index", "observations": [],
             "latest_value": "300", "latest_date": "2026-11-01", "change_from_previous": "0",
             "yoy_change_percent": "2.8", "yoy_base_date": "2025-11-01"},
        ], "caveats": [],
    })
    ecb = EcbMacroOverview.model_validate({
        "retrieved_at_utc": datetime(2026, 12, 18, tzinfo=UTC),
        "status": "connected", "series": [
            {"key": "ECB_DEPOSIT_RATE", "flow": "FM", "series_key": "D.U2.EUR.4F.KR.DFR.LEV",
             "label": "ECB deposit", "frequency": "Daily", "units": "Percent",
             "source": "ECB", "interpretation": "rate", "observations": [],
             "latest_value": "2.0", "latest_date": "2026-12-17", "change_from_previous": "0"},
            {"key": "EURO_AREA_HICP_YOY", "flow": "HICP", "series_key": "M.U2.N.000000.4D0.ANR",
             "label": "HICP", "frequency": "Monthly", "units": "Percent",
             "source": "Eurostat", "interpretation": "inflation", "observations": [],
             "latest_value": "2.1", "latest_date": "2026-11", "change_from_previous": "0"},
        ], "caveats": [],
    })

    async def fake_fred():
        return fred

    async def fake_ecb():
        return ecb

    monkeypatch.setattr(main, "fetch_fred_macro_overview", fake_fred)
    monkeypatch.setattr(main, "fetch_ecb_macro_overview", fake_ecb)
    response = TestClient(main.app).get("/api/macro/transatlantic/overview")
    assert response.status_code == 200
    assert response.json()["status"] == "complete"
    assert response.json()["differentials"][0]["united_states_minus_euro_area"] == "1.5"
