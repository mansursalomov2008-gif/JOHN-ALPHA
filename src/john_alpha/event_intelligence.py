"""Аналитика сюрприза макропубликаций без вывода торгового направления."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from john_alpha.event_calendar import EconomicEvent


class EventIntelligenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event: EconomicEvent

    @model_validator(mode="after")
    def require_released_consensus_data(self):
        if self.event.status != "released":
            raise ValueError("Анализ сюрприза доступен только после публикации события")
        if self.event.actual is None or self.event.forecast is None:
            raise ValueError("Для расчёта необходимы подтверждённые actual и forecast")
        return self


class EventIntelligenceResult(BaseModel):
    event_id: str
    title: str
    source_name: str
    source_url: str
    release_period: str | None
    unit: str | None
    actual: Decimal
    forecast: Decimal
    previous: Decimal | None
    surprise: Decimal
    surprise_class: Literal["above_consensus", "below_consensus", "in_line"]
    interpretation_ru: str
    market_direction: Literal["NOT_DETERMINED"] = "NOT_DETERMINED"
    limitations: list[str] = Field(default_factory=list)


def analyze_event_surprise(request: EventIntelligenceRequest) -> EventIntelligenceResult:
    """Compare published actual with an explicitly supplied consensus forecast."""
    event = request.event
    assert event.actual is not None and event.forecast is not None
    surprise = event.actual - event.forecast
    if surprise > 0:
        classification = "above_consensus"
        interpretation = "Фактическое значение выше предоставленного консенсуса."
    elif surprise < 0:
        classification = "below_consensus"
        interpretation = "Фактическое значение ниже предоставленного консенсуса."
    else:
        classification = "in_line"
        interpretation = "Фактическое значение совпало с предоставленным консенсусом."

    return EventIntelligenceResult(
        event_id=event.event_id,
        title=event.title,
        source_name=event.source_name,
        source_url=event.source_url,
        release_period=event.release_period,
        unit=event.unit,
        actual=event.actual,
        forecast=event.forecast,
        previous=event.previous,
        surprise=surprise,
        surprise_class=classification,
        interpretation_ru=interpretation,
        limitations=[
            "Сюрприз рассчитан как actual минус forecast; единицы измерения должны совпадать.",
            "Выше/ниже консенсуса не означает автоматически укрепление или ослабление валюты.",
            "Рыночная реакция зависит от компонентов релиза, пересмотров previous, ожиданий, позиционирования и режима рынка.",
            "Прогноз и факт должны поступать из проверенного источника; модуль не создаёт и не проверяет их самостоятельно.",
        ],
    )
