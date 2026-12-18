from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.main import app
from john_alpha.portfolio_stress import PortfolioStressRequest, run_portfolio_stress_test

client = TestClient(app)


def sample_request() -> PortfolioStressRequest:
    return PortfolioStressRequest.model_validate({
        "equity": "100000",
        "positions": [
            {"symbol": "EURUSD", "direction": "long", "notional": "50000"},
            {"symbol": "XAUUSD", "direction": "short", "notional": "20000"},
        ],
        "scenarios": [
            {"name": "USD strength", "shocks_percent": {"EURUSD": "-3", "XAUUSD": "-5"}},
            {"name": "Risk-on", "shocks_percent": {"EURUSD": "2", "XAUUSD": "4"}},
        ],
        "max_stress_loss_percent": "2",
    })


def test_stress_test_calculates_long_and_short_impacts() -> None:
    result = run_portfolio_stress_test(sample_request())

    usd_strength = result.scenarios[0]
    assert usd_strength.position_impacts["EURUSD"] == Decimal("-1500")
    assert usd_strength.position_impacts["XAUUSD"] == Decimal("1000")
    assert usd_strength.estimated_pnl == Decimal("-500")
    assert usd_strength.stressed_equity == Decimal("99500")
    assert result.worst_scenario == "USD strength"


def test_stress_test_marks_scenario_loss_limit_breach() -> None:
    request = PortfolioStressRequest.model_validate({
        "equity": "100000",
        "positions": [{"symbol": "EURUSD", "direction": "long", "notional": "100000"}],
        "scenarios": [{"name": "Severe shock", "shocks_percent": {"EURUSD": "-5"}}],
        "max_stress_loss_percent": "5",
    })

    result = run_portfolio_stress_test(request)

    assert result.scenarios[0].loss_limit_breached
    assert result.worst_stressed_equity == Decimal("95000")


def test_positive_scenario_pnl_does_not_breach_loss_limit() -> None:
    request = PortfolioStressRequest.model_validate({
        "equity": "50000",
        "positions": [{"symbol": "EURUSD", "direction": "short", "notional": "20000"}],
        "scenarios": [{"name": "Euro decline", "shocks_percent": {"EURUSD": "-2"}}],
    })

    result = run_portfolio_stress_test(request)

    assert result.scenarios[0].estimated_pnl == Decimal("400")
    assert not result.scenarios[0].loss_limit_breached


def test_rejects_scenario_missing_position_shock() -> None:
    with pytest.raises(ValidationError):
        PortfolioStressRequest.model_validate({
            "equity": "50000",
            "positions": [
                {"symbol": "EURUSD", "direction": "long", "notional": "10000"},
                {"symbol": "XAUUSD", "direction": "short", "notional": "5000"},
            ],
            "scenarios": [{"name": "Incomplete", "shocks_percent": {"EURUSD": "-2"}}],
        })


def test_rejects_duplicate_symbols_in_stress_positions() -> None:
    with pytest.raises(ValidationError):
        PortfolioStressRequest.model_validate({
            "equity": "50000",
            "positions": [
                {"symbol": "EURUSD", "direction": "long", "notional": "10000"},
                {"symbol": "eurusd", "direction": "short", "notional": "5000"},
            ],
            "scenarios": [{"name": "Shock", "shocks_percent": {"EURUSD": "-2"}}],
        })


def test_stress_api_returns_worst_scenario() -> None:
    response = client.post("/api/risk/portfolio/stress", json={
        "equity": "100000",
        "positions": [{"symbol": "EURUSD", "direction": "long", "notional": "50000"}],
        "scenarios": [{"name": "EUR down", "shocks_percent": {"EURUSD": "-4"}}],
    })

    assert response.status_code == 200
    assert response.json()["worst_scenario"] == "EUR down"
    assert Decimal(response.json()["worst_estimated_pnl"]) == Decimal("-2000")


def test_rejects_invalid_position_direction() -> None:
    with pytest.raises(ValidationError):
        PortfolioStressRequest.model_validate({
            "equity": "50000",
            "positions": [{"symbol": "EURUSD", "direction": "sideways", "notional": "10000"}],
            "scenarios": [{"name": "Shock", "shocks_percent": {"EURUSD": "-2"}}],
        })
