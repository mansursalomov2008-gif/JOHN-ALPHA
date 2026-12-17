from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.main import app
from john_alpha.portfolio_risk import PortfolioRiskRequest, assess_portfolio_risk

client = TestClient(app)


def test_portfolio_risk_aggregates_gross_and_net_exposure() -> None:
    request = PortfolioRiskRequest.model_validate({
        "equity": "50000",
        "positions": [
            {"symbol": "EURUSD", "asset_class": "FX", "direction": "long", "notional": "100000", "stop_risk": "250"},
            {"symbol": "XAUUSD", "asset_class": "METALS", "direction": "short", "notional": "40000", "stop_risk": "200"},
        ],
    })

    result = assess_portfolio_risk(request)

    assert result.total_stop_risk == Decimal("450")
    assert result.total_stop_risk_percent == Decimal("0.9")
    assert result.gross_exposure == Decimal("140000")
    assert result.gross_exposure_multiple == Decimal("2.8")
    assert result.net_exposure == Decimal("60000")
    assert result.decision == "WITHIN_LIMITS"


def test_portfolio_risk_flags_total_stop_risk_breach() -> None:
    request = PortfolioRiskRequest.model_validate({
        "equity": "10000",
        "max_total_stop_risk_percent": "2",
        "positions": [
            {"symbol": "EURUSD", "asset_class": "FX", "direction": "long", "notional": "10000", "stop_risk": "250"},
        ],
    })

    result = assess_portfolio_risk(request)

    assert result.within_risk_limit is False
    assert result.decision == "LIMIT_BREACH"
    assert any("совокупного риска" in warning for warning in result.warnings)


def test_portfolio_risk_flags_gross_exposure_breach() -> None:
    request = PortfolioRiskRequest.model_validate({
        "equity": "10000",
        "max_gross_exposure_multiple": "2",
        "positions": [
            {"symbol": "EURUSD", "asset_class": "FX", "direction": "long", "notional": "30000", "stop_risk": "50"},
        ],
    })

    result = assess_portfolio_risk(request)

    assert result.within_gross_exposure_limit is False
    assert result.decision == "LIMIT_BREACH"


def test_empty_portfolio_is_reported_without_invented_exposure() -> None:
    result = assess_portfolio_risk(PortfolioRiskRequest(equity=Decimal("10000"), positions=[]))

    assert result.gross_exposure == 0
    assert result.total_stop_risk == 0
    assert result.decision == "WITHIN_LIMITS"
    assert any("Портфель пуст" in warning for warning in result.warnings)


def test_duplicate_symbol_and_direction_is_rejected() -> None:
    with pytest.raises(ValidationError):
        PortfolioRiskRequest.model_validate({
            "equity": "10000",
            "positions": [
                {"symbol": "EURUSD", "asset_class": "FX", "direction": "long", "notional": "1000", "stop_risk": "10"},
                {"symbol": "eurusd", "asset_class": "FX", "direction": "long", "notional": "2000", "stop_risk": "20"},
            ],
        })


def test_portfolio_risk_api_returns_guardrail_decision() -> None:
    response = client.post("/api/risk/portfolio", json={
        "equity": "50000",
        "positions": [
            {"symbol": "EURUSD", "asset_class": "FX", "direction": "long", "notional": "100000", "stop_risk": "250"}
        ],
    })

    assert response.status_code == 200
    assert response.json()["decision"] == "WITHIN_LIMITS"
    assert Decimal(response.json()["total_stop_risk_percent"]) == Decimal("0.5")
