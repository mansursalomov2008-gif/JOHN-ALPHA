"""Configurable prop-account drawdown guardrails; no firm rules are hardcoded."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DrawdownGuardRequest(BaseModel):
    """Equity snapshots and user-selected loss limits, all in account currency."""

    model_config = ConfigDict(extra="forbid")

    current_equity: Decimal = Field(gt=0)
    day_start_equity: Decimal = Field(gt=0)
    initial_balance: Decimal = Field(gt=0)
    high_water_mark: Decimal = Field(gt=0)
    max_daily_loss_percent: Decimal = Field(default=Decimal("5"), gt=0, le=100)
    max_total_loss_percent: Decimal = Field(default=Decimal("10"), gt=0, le=100)
    max_trailing_drawdown_percent: Decimal = Field(default=Decimal("10"), gt=0, le=100)

    @model_validator(mode="after")
    def validate_equity_reference_points(self) -> "DrawdownGuardRequest":
        if self.high_water_mark < self.current_equity:
            raise ValueError("high_water_mark must be greater than or equal to current_equity")
        return self


class DrawdownGuardResult(BaseModel):
    current_equity: Decimal
    daily_loss_amount: Decimal
    daily_loss_percent: Decimal
    total_loss_amount: Decimal
    total_loss_percent: Decimal
    trailing_drawdown_amount: Decimal
    trailing_drawdown_percent: Decimal
    daily_limit_breached: bool
    total_limit_breached: bool
    trailing_limit_breached: bool
    status: Literal["TRADING_ALLOWED", "TRADING_BLOCKED"]
    warnings: list[str]


def assess_drawdown_limits(request: DrawdownGuardRequest) -> DrawdownGuardResult:
    """Block trading when any configured loss threshold is reached or exceeded."""
    daily_loss = max(request.day_start_equity - request.current_equity, Decimal("0"))
    total_loss = max(request.initial_balance - request.current_equity, Decimal("0"))
    trailing_loss = max(request.high_water_mark - request.current_equity, Decimal("0"))

    daily_pct = daily_loss / request.day_start_equity * Decimal("100")
    total_pct = total_loss / request.initial_balance * Decimal("100")
    trailing_pct = trailing_loss / request.high_water_mark * Decimal("100")

    daily_breached = daily_pct >= request.max_daily_loss_percent
    total_breached = total_pct >= request.max_total_loss_percent
    trailing_breached = trailing_pct >= request.max_trailing_drawdown_percent

    warnings: list[str] = []
    if daily_breached:
        warnings.append("Достигнут или превышен установленный лимит дневного убытка.")
    if total_breached:
        warnings.append("Достигнут или превышен установленный лимит общего убытка.")
    if trailing_breached:
        warnings.append("Достигнут или превышен лимит просадки от максимума капитала.")
    if not warnings:
        warnings.append("Все три проверенных лимита находятся в пределах заданных значений.")
    warnings.append(
        "Результат зависит от корректности введённых снимков equity и настроек. "
        "Время сброса дневного лимита, комиссии, правила конкретной проп-фирмы "
        "и ограничения по открытым позициям отдельно не проверяются."
    )

    blocked = daily_breached or total_breached or trailing_breached
    return DrawdownGuardResult(
        current_equity=request.current_equity,
        daily_loss_amount=daily_loss,
        daily_loss_percent=daily_pct,
        total_loss_amount=total_loss,
        total_loss_percent=total_pct,
        trailing_drawdown_amount=trailing_loss,
        trailing_drawdown_percent=trailing_pct,
        daily_limit_breached=daily_breached,
        total_limit_breached=total_breached,
        trailing_limit_breached=trailing_breached,
        status="TRADING_BLOCKED" if blocked else "TRADING_ALLOWED",
        warnings=warnings,
    )
