"""Transparent rule-based macro regime classification from explicitly supplied observations."""
from datetime import UTC
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

GrowthState = Literal["accelerating", "stable", "slowing"]
InflationState = Literal["rising", "stable", "falling"]
PolicyState = Literal["restrictive", "neutral", "accommodative"]
ConditionsState = Literal["tightening", "stable", "easing"]
RiskState = Literal["risk_on", "neutral", "risk_off"]


class MacroRegimeRequest(BaseModel):
    """A point-in-time qualitative snapshot; values are supplied by the analyst."""

    model_config = ConfigDict(extra="forbid")

    as_of_utc: str = Field(min_length=10, max_length=40)
    growth: GrowthState
    inflation: InflationState
    monetary_policy: PolicyState
    financial_conditions: ConditionsState
    risk_sentiment: RiskState
    confidence: Literal["low", "medium", "high"] = "medium"
    sources: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_timestamp(self) -> "MacroRegimeRequest":
        from datetime import datetime

        try:
            parsed = datetime.fromisoformat(self.as_of_utc.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("as_of_utc must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None:
            raise ValueError("as_of_utc must include a timezone")
        if parsed.utcoffset() != UTC.utcoffset(parsed):
            raise ValueError("as_of_utc must be expressed in UTC")
        if any(not source.strip() for source in self.sources):
            raise ValueError("sources must not contain empty values")
        return self


class MacroRegimeResult(BaseModel):
    as_of_utc: str
    regime: Literal[
        "GOLDILOCKS", "REFLATION", "DISINFLATIONARY_GROWTH",
        "STAGFLATION_RISK", "GROWTH_SLOWDOWN", "MIXED",
    ]
    macro_bias: str
    risk_environment: Literal["RISK_ON", "NEUTRAL", "RISK_OFF", "MIXED"]
    confidence: Literal["low", "medium", "high"]
    drivers: list[str]
    caveats: list[str]
    sources: list[str]


def classify_macro_regime(request: MacroRegimeRequest) -> MacroRegimeResult:
    """Classify only the supplied snapshot; no live data or hidden inference."""
    drivers: list[str] = []
    caveats = [
        "Классификация основана только на качественных входных данных аналитика.",
        "Это не прогноз доходности и не торговый сигнал.",
        "Без количественных рядов, временной истории и проверки источников режим не подтверждён статистически.",
    ]

    growth_positive = request.growth == "accelerating"
    growth_negative = request.growth == "slowing"
    inflation_hot = request.inflation == "rising"
    inflation_cooling = request.inflation == "falling"

    if growth_positive:
        drivers.append("Экономический рост ускоряется")
    elif growth_negative:
        drivers.append("Экономический рост замедляется")
    else:
        drivers.append("Экономический рост стабилен")

    if inflation_hot:
        drivers.append("Инфляционное давление усиливается")
    elif inflation_cooling:
        drivers.append("Инфляционное давление ослабевает")
    else:
        drivers.append("Инфляция стабильна")

    if request.monetary_policy == "restrictive":
        drivers.append("Денежно-кредитная политика ограничительная")
    elif request.monetary_policy == "accommodative":
        drivers.append("Денежно-кредитная политика стимулирующая")
    else:
        drivers.append("Денежно-кредитная политика нейтральная")

    if request.financial_conditions == "tightening":
        drivers.append("Финансовые условия ужесточаются")
    elif request.financial_conditions == "easing":
        drivers.append("Финансовые условия смягчаются")
    else:
        drivers.append("Финансовые условия стабильны")

    conflicting_risk_inputs = (
        (request.risk_sentiment == "risk_on" and request.financial_conditions == "tightening")
        or (request.risk_sentiment == "risk_off" and request.financial_conditions == "easing")
    )
    if conflicting_risk_inputs:
        risk_environment = "MIXED"
        drivers.append("Рыночные настроения расходятся с направлением финансовых условий")
        caveats.append(
            "Risk-On/Risk-Off не подтверждён однозначно: настроения и финансовые условия дают конфликтующие сигналы."
        )
    elif request.risk_sentiment == "risk_off":
        risk_environment = "RISK_OFF"
    elif request.risk_sentiment == "risk_on":
        risk_environment = "RISK_ON"
    else:
        risk_environment = "NEUTRAL"

    if growth_negative and inflation_hot:
        regime = "STAGFLATION_RISK"
        macro_bias = "Рост под давлением; инфляционные риски повышены"
    elif growth_negative:
        regime = "GROWTH_SLOWDOWN"
        macro_bias = "Преобладает риск замедления экономической активности"
    elif growth_positive and inflation_hot:
        regime = "REFLATION"
        macro_bias = "Ускорение роста сопровождается усилением инфляции"
    elif growth_positive and inflation_cooling:
        regime = "GOLDILOCKS"
        macro_bias = "Рост ускоряется при ослаблении инфляционного давления"
    elif growth_positive:
        regime = "DISINFLATIONARY_GROWTH"
        macro_bias = "Рост поддерживает активность; инфляция не ускоряется"
    else:
        regime = "MIXED"
        macro_bias = "Смешанный режим: направленное макро-преимущество не установлено"

    if request.confidence == "low":
        caveats.append("Уровень уверенности низкий: не использовать классификацию как самостоятельное основание для решения.")
    if not request.sources:
        caveats.append("Источники входных оценок не указаны.")

    return MacroRegimeResult(
        as_of_utc=request.as_of_utc,
        regime=regime,
        macro_bias=macro_bias,
        risk_environment=risk_environment,
        confidence=request.confidence,
        drivers=drivers,
        caveats=caveats,
        sources=request.sources,
    )
