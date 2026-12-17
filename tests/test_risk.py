from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.main import app
from john_alpha.risk import PositionRiskRequest, calculate_position_risk

client = TestClient(app)


def test_buy_position_size_respects_fixed_risk_and_reward_ratio() -> None:
    request = PositionRiskRequest(
        account_equity=Decimal("50000"),
        risk_percent=Decimal("0.5"),
        entry_price=Decimal("1.1000"),
        stop_loss=Decimal("1.0950"),
        take_profit=Decimal("1.1100"),
        contract_value_per_price_unit=Decimal("100000"),
        direction="BUY",
    )

    result = calculate_position_risk(request)

    assert result.risk_amount == Decimal("250")
    assert result.position_units == Decimal("0.5")
    assert result.potential_loss == Decimal("250")
    assert result.potential_profit == Decimal("500")
    assert result.risk_reward_ratio == Decimal("2")


def test_sell_position_size_calculates_correctly() -> None:
    request = PositionRiskRequest(
        account_equity=Decimal("10000"),
        risk_percent=Decimal("1"),
        entry_price=Decimal("200"),
        stop_loss=Decimal("202"),
        take_profit=Decimal("196"),
        contract_value_per_price_unit=Decimal("1"),
        direction="sell",
    )

    result = calculate_position_risk(request)

    assert result.position_units == Decimal("50")
    assert result.risk_reward_ratio == Decimal("2")


@pytest.mark.parametrize(
    "overrides",
    [
        {"direction": "hold"},
        {"direction": "buy", "stop_loss": "1.1010"},
        {"direction": "buy", "take_profit": "1.0990"},
        {"direction": "sell", "stop_loss": "1.0990"},
        {"direction": "sell", "take_profit": "1.1010"},
        {"risk_percent": "5.01"},
    ],
)
def test_invalid_trade_geometry_is_rejected(overrides: dict[str, str]) -> None:
    payload = {
        "account_equity": "10000",
        "risk_percent": "0.5",
        "entry_price": "1.1000",
        "stop_loss": "1.0950",
        "take_profit": "1.1100",
        "contract_value_per_price_unit": "100000",
        "direction": "buy",
    }
    payload.update(overrides)

    with pytest.raises(ValidationError):
        PositionRiskRequest.model_validate(payload)


def test_position_risk_api_returns_transparent_calculation() -> None:
    response = client.post(
        "/api/risk/position-size",
        json={
            "account_equity": "50000",
            "risk_percent": "0.5",
            "entry_price": "1.1000",
            "stop_loss": "1.0950",
            "take_profit": "1.1100",
            "contract_value_per_price_unit": "100000",
            "direction": "buy",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert Decimal(body["risk_amount"]) == Decimal("250")
    assert Decimal(body["risk_reward_ratio"]) == Decimal("2")
    assert "не учитывает комиссию" in body["assumptions"][0]


def test_position_risk_api_rejects_wrong_direction_geometry() -> None:
    response = client.post(
        "/api/risk/position-size",
        json={
            "account_equity": "50000",
            "risk_percent": "0.5",
            "entry_price": "1.1000",
            "stop_loss": "1.1050",
            "take_profit": "1.1100",
            "contract_value_per_price_unit": "100000",
            "direction": "buy",
        },
    )

    assert response.status_code == 422
