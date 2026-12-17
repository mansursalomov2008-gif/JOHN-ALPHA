"""Deterministic position-risk calculations; this module never creates trade signals."""
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PositionRiskRequest(BaseModel):
    """Inputs required to estimate position size from a fixed monetary risk."""

    model_config = ConfigDict(extra="forbid")

    account_equity: Decimal = Field(gt=0, description="Account equity in account currency")
    risk_percent: Decimal = Field(gt=0, le=5, description="Risk percentage of account equity")
    entry_price: Decimal = Field(gt=0)
    stop_loss: Decimal = Field(gt=0)
    take_profit: Decimal = Field(gt=0)
    contract_value_per_price_unit: Decimal = Field(
        default=Decimal("1"),
        gt=0,
        description="Account-currency P/L for one price-unit move per position unit",
    )
    direction: str

    @model_validator(mode="after")
    def validate_trade_geometry(self) -> "PositionRiskRequest":
        direction = self.direction.strip().lower()
        if direction not in {"buy", "sell"}:
            raise ValueError("direction must be 'buy' or 'sell'")
        object.__setattr__(self, "direction", direction)
        if self.stop_loss == self.entry_price:
            raise ValueError("stop_loss must differ from entry_price")
        if direction == "buy":
            if self.stop_loss >= self.entry_price:
                raise ValueError("BUY stop_loss must be below entry_price")
            if self.take_profit <= self.entry_price:
                raise ValueError("BUY take_profit must be above entry_price")
        else:
            if self.stop_loss <= self.entry_price:
                raise ValueError("SELL stop_loss must be above entry_price")
            if self.take_profit >= self.entry_price:
                raise ValueError("SELL take_profit must be below entry_price")
        return self


class PositionRiskResult(BaseModel):
    """Transparent position sizing result before fees, slippage and gaps."""

    risk_amount: Decimal
    stop_distance: Decimal
    reward_distance: Decimal
    risk_per_position_unit: Decimal
    position_units: Decimal
    potential_loss: Decimal
    potential_profit: Decimal
    risk_reward_ratio: Decimal
    assumptions: list[str]


def calculate_position_risk(request: PositionRiskRequest) -> PositionRiskResult:
    """Calculate size from stop distance and explicit contract value."""
    try:
        risk_amount = request.account_equity * request.risk_percent / Decimal("100")
        stop_distance = abs(request.entry_price - request.stop_loss)
        reward_distance = abs(request.take_profit - request.entry_price)
        risk_per_unit = stop_distance * request.contract_value_per_price_unit
        position_units = risk_amount / risk_per_unit
        potential_profit = (
            reward_distance * request.contract_value_per_price_unit * position_units
        )
        ratio = potential_profit / risk_amount
    except (InvalidOperation, ZeroDivisionError) as exc:
        raise ValueError("Unable to calculate position risk from supplied values") from exc

    return PositionRiskResult(
        risk_amount=risk_amount,
        stop_distance=stop_distance,
        reward_distance=reward_distance,
        risk_per_position_unit=risk_per_unit,
        position_units=position_units,
        potential_loss=risk_amount,
        potential_profit=potential_profit,
        risk_reward_ratio=ratio,
        assumptions=[
            "Расчёт не учитывает комиссию, спред, проскальзывание и гэпы.",
            "contract_value_per_price_unit должен быть задан в валюте счёта.",
            "Это расчёт размера позиции, а не торговый сигнал.",
        ],
    )
