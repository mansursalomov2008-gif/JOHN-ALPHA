"""Offline tests for the ECB SDMX adapter."""
from decimal import Decimal

import httpx
import pytest

from john_alpha.market_data.ecb import ECBAPIError, ECBClient


def test_ecb_validates_series_request() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        ECBClient().get_observations("EXR", "")


def test_ecb_validates_period_range() -> None:
    with pytest.raises(ValueError, match="start_period"):
        ECBClient().get_observations("EXR", "D.USD.EUR.SP00.A", start_period="2025-02-01", end_period="2025-01-01")


def test_ecb_parses_csv_and_missing_values(monkeypatch: pytest.MonkeyPatch) -> None:
    csv_body = "FREQ,CURRENCY_DENOM,CURRENCY,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\nD,EUR,USD,SP00,A,2025-01-02,1.03\nD,EUR,USD,SP00,A,2025-01-03,\n"
    class FakeResponse:
        text = csv_body
        def raise_for_status(self) -> None: pass
    class FakeClient:
        def __init__(self, **kwargs: object) -> None: pass
        def __enter__(self): return self
        def __exit__(self, *args: object) -> None: pass
        def get(self, *args: object, **kwargs: object) -> FakeResponse: return FakeResponse()
    monkeypatch.setattr(httpx, "Client", FakeClient)
    items = ECBClient().get_observations("EXR", "D.USD.EUR.SP00.A")
    assert items[0].value == Decimal("1.03")
    assert items[0].period == "2025-01-02"
    assert items[1].value is None
    assert items[0].dimensions["CURRENCY"] == "USD"


def test_ecb_rejects_malformed_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        text = "NOT_A_VALID_ECB_EXPORT\nfoo\n"
        def raise_for_status(self) -> None: pass
    class FakeClient:
        def __init__(self, **kwargs: object) -> None: pass
        def __enter__(self): return self
        def __exit__(self, *args: object) -> None: pass
        def get(self, *args: object, **kwargs: object) -> FakeResponse: return FakeResponse()
    monkeypatch.setattr(httpx, "Client", FakeClient)
    with pytest.raises(ECBAPIError, match="missing"):
        ECBClient().get_observations("EXR", "D.USD.EUR.SP00.A")
