"""Point-in-time cross-region macro research features; no trading signals."""
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from john_alpha.macro_history import MacroObservation


class MacroResearchRequest(BaseModel):
    """Explicit series mapping avoids silently comparing unlike macro measures."""

    model_config = ConfigDict(extra="forbid")
    as_of: datetime
    us_policy_series: str = Field(min_length=1, max_length=80)
    euro_policy_series: str = Field(min_length=1, max_length=80)
    us_inflation_series: str | None = Field(default=None, min_length=1, max_length=80)
    euro_inflation_series: str | None = Field(default=None, min_length=1, max_length=80)


class MacroResearchPair(BaseModel):
    metric: str
    us_series_id: str
    euro_series_id: str
    us_value: Decimal | None
    us_period: str | None
    us_unit: str | None
    us_source: str | None
    euro_value: Decimal | None
    euro_period: str | None
    euro_unit: str | None
    euro_source: str | None
    us_minus_euro: Decimal | None
    periods_match: bool | None
    status: str
    interpretation: str


class MacroResearchReport(BaseModel):
    as_of: datetime
    policy_rate_differential: MacroResearchPair
    inflation_differential: MacroResearchPair | None
    regime_context: str
    trading_signal: str = "NONE"
    caveats: list[str]


def _latest(observations: list[MacroObservation], series_id: str) -> MacroObservation | None:
    candidates = [item for item in observations if item.series_id == series_id]
    if not candidates:
        return None
    # Do not silently choose between competing providers for the newest period.
    newest_period = max(item.observation_period for item in candidates)
    newest = [item for item in candidates if item.observation_period == newest_period]
    if len({item.source_name for item in newest}) > 1:
        return None
    return max(newest, key=lambda item: item.vintage_at)


def _has_source_conflict(observations: list[MacroObservation], series_id: str) -> bool:
    candidates = [item for item in observations if item.series_id == series_id]
    if not candidates:
        return False
    newest_period = max(item.observation_period for item in candidates)
    newest = [item for item in candidates if item.observation_period == newest_period]
    return len({item.source_name for item in newest}) > 1


def _pair(
    metric: str,
    us_id: str,
    euro_id: str,
    observations: list[MacroObservation],
    interpretation: str,
) -> MacroResearchPair:
    us = _latest(observations, us_id)
    euro = _latest(observations, euro_id)
    compatible = bool(us and euro and us.unit.strip().lower() == euro.unit.strip().lower())
    value = us.value - euro.value if compatible and us and euro else None
    source_conflict = _has_source_conflict(observations, us_id) or _has_source_conflict(
        observations, euro_id
    )
    status = "complete" if value is not None else (
        "source_conflict" if source_conflict else (
            "missing_data" if not us or not euro else "unit_mismatch"
        )
    )
    return MacroResearchPair(
        metric=metric,
        us_series_id=us_id,
        euro_series_id=euro_id,
        us_value=us.value if us else None,
        us_period=us.observation_period if us else None,
        us_unit=us.unit if us else None,
        us_source=us.source_name if us else None,
        euro_value=euro.value if euro else None,
        euro_period=euro.observation_period if euro else None,
        euro_unit=euro.unit if euro else None,
        euro_source=euro.source_name if euro else None,
        us_minus_euro=value,
        periods_match=(
            us.observation_period == euro.observation_period
            if us is not None and euro is not None else None
        ),
        status=status,
        interpretation=interpretation,
    )


def build_macro_research_report(
    *, as_of: datetime, observations: list[MacroObservation],
    us_policy_series: str, euro_policy_series: str,
    us_inflation_series: str | None = None,
    euro_inflation_series: str | None = None,
) -> MacroResearchReport:
    """Calculate explicit US-minus-euro-area spreads from a PIT snapshot."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of должен содержать часовой пояс")
    future_vintages = [
        item for item in observations
        if item.vintage_at > as_of
    ]
    if future_vintages:
        raise ValueError(
            "Point-in-Time набор содержит версии, опубликованные позже as_of"
        )
    if bool(us_inflation_series) != bool(euro_inflation_series):
        raise ValueError("Для инфляционного дифференциала укажите обе серии")
    policy = _pair(
        "policy_rate_spread", us_policy_series, euro_policy_series, observations,
        "Разность ставок США минус еврозона. Ставки должны иметь одинаковые единицы и сопоставимые определения.",
    )
    inflation = None
    if us_inflation_series and euro_inflation_series:
        inflation = _pair(
            "inflation_spread", us_inflation_series, euro_inflation_series, observations,
            "Разность инфляционных показателей США минус еврозона. Сопоставимость методологий требует отдельной проверки.",
        )
    complete = policy.status == "complete" and (
        inflation is None or inflation.status == "complete"
    )
    if not complete:
        context = "INSUFFICIENT_DATA"
    elif policy.us_minus_euro is not None and policy.us_minus_euro > 0:
        context = "US_POLICY_RATE_ABOVE_EURO_AREA"
    elif policy.us_minus_euro is not None and policy.us_minus_euro < 0:
        context = "EURO_AREA_POLICY_RATE_ABOVE_US"
    else:
        context = "POLICY_RATES_EQUAL"
    return MacroResearchReport(
        as_of=as_of,
        policy_rate_differential=policy,
        inflation_differential=inflation,
        regime_context=context,
        caveats=[
            "Используется только переданный Point-in-Time набор; будущие vintages не должны попадать в observations.",
            "Сравнение выбирает последнее наблюдение отдельно для каждой серии; periods_match показывает только точное совпадение меток периода, но не гарантирует методологическую сопоставимость.",
            "Одинаковая строка unit не гарантирует одинаковую методологию или экономический смысл показателей.",
            "Инфляционный дифференциал допустим только для заранее согласованных годовых темпов, а не для сырых индексов CPI/HICP.",
            "Дифференциалы не учитывают ожидания ставок, реальные доходности, OIS, риск-премии и позиционирование.",
            "Результат — исследовательский контекст, не прогноз и не BUY/SELL сигнал.",
        ],
    )
