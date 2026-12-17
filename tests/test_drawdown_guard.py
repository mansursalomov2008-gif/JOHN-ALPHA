from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.drawdown_guard import DrawdownGuardRequest, assess_drawdown_limits
from john_alpha.main import app

client = TestClient(app)


def test_drawdown_guard_allows_account_inside_all_limits() -> None:
    request = DrawdownGuardRequest(
        current_equity=Decimal("49800"),
        day_start_equity=Decimal("50000"),
        initial_balance=Decimal("50000"),
        high_water_mark=Decimal("50500"),
    )

    result = assess_drawdown_limits(request)

    assert result.status == "TRADING_ALLOWED"
    assert result.daily_loss_amount == Decimal("200")
    assert result.daily_loss_percent == Decimal("0.4")
    assert result.total_loss_amount == Decimal("200")
    assert result.trailing_drawdown_amount == Decimal("700")
    assert not result.daily_limit_breached
    assert not result.total_limit_breached
    assert not result.trailing_limit_breached


def test_daily_loss_limit_blocks_at_exact_threshold() -> None:
    request = DrawdownGuardRequest(
        current_equity=Decimal("47500"),
        day_start_equity=Decimal("50000"),
        initial_balance=Decimal("50000"),
        high_water_mark=Decimal("50000"),
        max_daily_loss_percent=Decimal("5"),
    )

    result = assess_drawdown_limits(request)

    assert result.daily_loss_percent == Decimal("5")
    assert result.daily_limit_breached
    assert result.status == "TRADING_BLOCKED"


def test_total_loss_limit_blocks_account() -> None:
    result = assess_drawdown_limits(DrawdownGuardRequest(
        current_equity=Decimal("45000"),
        day_start_equity=Decimal("46000"),
        initial_balance=Decimal("50000"),
        high_water_mark=Decimal("50000"),
        max_total_loss_percent=Decimal("10"),
    ))

    assert result.total_loss_percent == Decimal("10")
    assert result.total_limit_breached
    assert result.status == "TRADING_BLOCKED"


def test_trailing_drawdown_limit_blocks_account() -> None:
    result = assess_drawdown_limits(DrawdownGuardRequest(
        current_equity=Decimal("47000"),
        day_start_equity=Decimal("48000"),
        initial_balance=Decimal("50000"),
        high_water_mark=Decimal("50000"),
        max_trailing_drawdown_percent=Decimal("6"),
    ))

    assert result.trailing_drawdown_percent == Decimal("6")
    assert result.trailing_limit_breached
    assert result.status == "TRADING_BLOCKED"


def test_profit_does_not_create_negative_loss_or_drawdown() -> None:
    result = assess_drawdown_limits(DrawdownGuardRequest(
        current_equity=Decimal("52000"),
        day_start_equity=Decimal("51000"),
        initial_balance=Decimal("50000"),
        high_water_mark=Decimal("52000"),
    ))

    assert result.daily_loss_amount == 0
    assert result.total_loss_amount == 0
    assert result.trailing_drawdown_amount == 0
    assert result.status == "TRADING_ALLOWED"


def test_high_water_mark_cannot_be_below_current_equity() -> None:
    with pytest.raises(ValidationError):
        DrawdownGuardRequest(
            current_equity=Decimal("51000"),
            day_start_equity=Decimal("50000"),
            initial_balance=Decimal("50000"),
            high_water_mark=Decimal("50000"),
        )


def test_drawdown_guard_api_returns_block_status() -> None:
    response = client.post("/api/risk/drawdown-guard", json={
        "current_equity": "47500",
        "day_start_equity": "50000",
        "initial_balance": "50000",
        "high_water_mark": "50000",
        "max_daily_loss_percent": "5",
    })

    assert response.status_code == 200
    assert response.json()["status"] == "TRADING_BLOCKED"
    assert response.json()["daily_limit_breached"] is True
