"""Portfolio-level pre-trade risk guardrails; not an execution engine."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PortfolioPosition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    asset_class: str = Field(min_length=1, max_length=32)
    direction: Literal["long", "short"]
    notional: Decimal = Field(gt=0)
    stop_risk: Decimal = Field(ge=0)


class PortfolioRiskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equity: Decimal = Field(gt=0)
    positions: list[PortfolioPosition] = Field(max_length=100)
    max_total_stop_risk_percent: Decimal = Field(default=Decimal("3"), gt=0, le=10)
    max_gross_exposure_multiple: Decimal = Field(default=Decimal("5"), gt=0, le=50)

    @model_validator(mode="after")
    def reject_duplicate_positions(self) -> "PortfolioRiskRequest":
        keys = [(p.symbol.upper(), p.direction) for p in self.positions]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate symbol and direction positions are not allowed")
        return self


class PortfolioRiskResult(BaseModel):
    equity: Decimal
    total_stop_risk: Decimal
    total_stop_risk_percent: Decimal
    gross_exposure: Decimal
    gross_exposure_multiple: Decimal
    net_exposure: Decimal
    within_risk_limit: bool
    within_gross_exposure_limit: bool
    decision: Literal["WITHIN_LIMITS", "LIMIT_BREACH"]
    warnings: list[str]


def assess_portfolio_risk(request: PortfolioRiskRequest) -> PortfolioRiskResult:
    """Aggregate declared position notionals and stop risks against explicit limits."""
    total_risk = sum((p.stop_risk for p in request.positions), Decimal("0"))
    gross = sum((p.notional for p in request.positions), Decimal("0"))
    net = sum(
        (p.notional if p.direction == "long" else -p.notional for p in request.positions),
        Decimal("0"),
    )
    risk_pct = total_risk / request.equity * Decimal("100")
    gross_multiple = gross / request.equity
    risk_ok = risk_pct <= request.max_total_stop_risk_percent
    gross_ok = gross_multiple <= request.max_gross_exposure_multiple
    warnings: list[str] = []
    if not risk_ok:
        warnings.append("Превышен лимит совокупного риска по Stop Loss.")
    if not gross_ok:
        warnings.append("Превышен лимит валовой экспозиции относительно капитала.")
    if not request.positions:
        warnings.append("Портфель пуст: экспозиция и риск равны нулю.")
    warnings.append(
        "Оценка основана на введённых пользователем notional и stop_risk; "
        "корреляции, гэпы, ликвидность, маржа и валютная конвертация не моделируются."
    )
    return PortfolioRiskResult(
        equity=request.equity,
        total_stop_risk=total_risk,
        total_stop_risk_percent=risk_pct,
        gross_exposure=gross,
        gross_exposure_multiple=gross_multiple,
        net_exposure=net,
        within_risk_limit=risk_ok,
        within_gross_exposure_limit=gross_ok,
        decision="WITHIN_LIMITS" if risk_ok and gross_ok else "LIMIT_BREACH",
        warnings=warnings,
    )
