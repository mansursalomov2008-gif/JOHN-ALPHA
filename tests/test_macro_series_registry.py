from fastapi.testclient import TestClient

from john_alpha.macro_series_registry import (
    get_macro_series_definition,
    list_macro_series_registry,
)
from john_alpha.main import app


def test_registry_contains_official_us_and_euro_area_candidates():
    entries = list_macro_series_registry()
    ids = {item.registry_id for item in entries}
    assert "US_REAL_GDP" in ids
    assert "US_CORE_CPI" in ids
    assert "US_TREASURY_10Y" in ids
    assert "EA_HICP_YOY" in ids
    assert "EA_ECB_DEPOSIT_RATE" in ids


def test_registry_keeps_broad_usd_index_distinct_from_dxy():
    item = get_macro_series_definition("US_BROAD_TRADE_WEIGHTED_USD")
    assert item is not None
    assert item.native_series_id == "DTWEXBGS"
    assert "не ICE DXY" in item.observation_semantics


def test_registry_preserves_native_inflation_semantics():
    us_cpi = get_macro_series_definition("US_CPI_ALL")
    euro_hicp = get_macro_series_definition("EA_HICP_YOY")
    assert us_cpi is not None and euro_hicp is not None
    assert us_cpi.native_unit.startswith("Index")
    assert euro_hicp.native_unit == "Percent change year over year"
    assert us_cpi.concept != euro_hicp.concept


def test_registry_region_filter_is_exact():
    entries = list_macro_series_registry(region="EURO_AREA")
    assert entries
    assert {item.region for item in entries} == {"EURO_AREA"}


def test_registry_api_returns_filtered_metadata():
    response = TestClient(app).get(
        "/api/macro/series-registry",
        params={"region": "US", "provider": "FRED"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload
    assert all(item["region"] == "US" for item in payload)
    assert all(item["provider"] == "FRED" for item in payload)
    assert any(item["native_series_id"] == "DGS10" for item in payload)


def test_registry_rejects_unknown_filter():
    response = TestClient(app).get(
        "/api/macro/series-registry",
        params={"region": "WORLD"},
    )
    assert response.status_code == 422
