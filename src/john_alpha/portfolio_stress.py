"""Transparent what-if portfolio stress testing from explicit user shocks."""
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StressPosition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    direction: str
    notional: Decimal = Field(gt=0)


class StressScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    # Signed percentage move of each underlying: + means price rises, - means it falls.
    shocks_percent: dict[str, Decimal] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def normalize_symbols(self) -> "StressScenario":
        normalized = {symbol.strip().upper(): shock for symbol, shock in self.shocks_percent.items()}
        if any(not symbol for symbol in normalized):
            raise ValueError("scenario symbols must not be empty")
        if len(normalized) != len(self.shocks_percent):
            raise ValueError("duplicate scenario symbols after normalization")
        object.__setattr__(self, "shocks_percent", normalized)
        return self


class PortfolioStressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equity: Decimal = Field(gt=0)
    positions: list[StressPosition] = Field(min_length=1, max_length=100)
    scenarios: list[StressScenario] = Field(min_length=1, max_length=30)
    max_stress_loss_percent: Decimal = Field(default=Decimal("10"), gt=0, le=100)

    @model_validator(mode="after")
    def validate_scenarios_and_positions(self) -> "PortfolioStressRequest":
        symbols = [position.symbol.strip().upper() for position in self.positions]
        if any(not symbol for symbol in symbols):
            raise ValueError("position symbols must not be empty")
        if len(symbols) != len(set(symbols)):
            raise ValueError("stress testing requires one net position per symbol")
        expected = set(symbols)
        names = [scenario.name.strip().casefold() for scenario in self.scenarios]
        if len(names) != len(set(names)):
            raise ValueError("scenario names must be unique")
        for scenario in self.scenarios:
            supplied = set(scenario.shocks_percent)
            if supplied != expected:
                raise ValueError(
                    f"scenario '{scenario.name}' must define exactly one shock for every position symbol"
                )
        return self


class StressScenarioResult(BaseModel):
    name: str
    estimated_pnl: Decimal
    stressed_equity: Decimal
    pnl_percent_of_equity: Decimal
    loss_limit_breached: bool
    position_impacts: dict[str, Decimal]


class PortfolioStressResult(BaseModel):
    equity: Decimal
    max_stress_loss_percent: Decimal
    worst_scenario: str
    worst_estimated_pnl: Decimal
    worst_stressed_equity: Decimal
    scenarios: list[StressScenarioResult]
    warnings: list[str]


def run_portfolio_stress_test(request: PortfolioStressRequest) -> PortfolioStressResult:
    """Apply user-specified underlying price shocks to long/short notionals."""
    results: list[StressScenarioResult] = []
    for scenario in request.scenarios:
        impacts: dict[str, Decimal] = {}
        for position in request.positions:
            symbol = position.symbol.strip().upper()
            direction = position.direction.strip().lower()
            if direction not in {"long", "short"}:
                raise ValueError("position direction must be 'long' or 'short'")
            sign = Decimal("1") if direction == "long" else Decimal("-1")
            impacts[symbol] = position.notional * scenario.shocks_percent[symbol] / Decimal("100") * sign
        pnl = sum(impacts.values(), Decimal("0"))
        stressed_equity = request.equity + pnl
        pnl_pct = pnl / request.equity * Decimal("100")
        loss_pct = max(-pnl_pct, Decimal("0"))
        results.append(StressScenarioResult(
            name=scenario.name,
            estimated_pnl=pnl,
            stressed_equity=stressed_equity,
            pnl_percent_of_equity=pnl_pct,
            loss_limit_breached=loss_pct >= request.max_stress_loss_percent,
            position_impacts=impacts,
        ))

    worst = min(results, key=lambda result: result.estimated_pnl)
    warnings = [
        "Сценарии являются what-if расчётами по введённым пользователем процентным изменениям, а не прогнозами.",
        "Модель предполагает линейную зависимость P/L от номинала; опционы, нелинейность, базис, корреляции, "
        "маржа, ликвидность, гэпы, комиссии, валютная конвертация и изменение хеджей не моделируются.",
        "Номиналы всех позиций должны быть выражены в валюте счёта или предварительно приведены к ней.",
        "Проверка лимита сравнивает убыток сценария с заданным процентом equity; это не заменяет лимиты проп-фирмы.",
    ]
    return PortfolioStressResult(
        equity=request.equity,
        max_stress_loss_percent=request.max_stress_loss_percent,
        worst_scenario=worst.name,
        worst_estimated_pnl=worst.estimated_pnl,
        worst_stressed_equity=worst.stressed_equity,
        scenarios=results,
        warnings=warnings,
    )
