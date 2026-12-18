"""Измерение наблюдаемой реакции рынка вокруг макроэкономических публикаций.

Расчёт описательный: временная близость не доказывает причинность.
"""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MarketReactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=160)
    symbol: str = Field(min_length=1, max_length=32)
    event_time_utc: datetime
    observation_time_utc: datetime
    price_before: Decimal = Field(gt=0)
    price_after: Decimal = Field(gt=0)
    observation_window_minutes: int = Field(gt=0, le=10080)
    quote_convention: str = Field(min_length=1, max_length=80)

    @field_validator("event_time_utc", "observation_time_utc")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Время должно содержать часовой пояс")
        return value.astimezone(UTC)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Тикер не может быть пустым")
        return normalized

    @model_validator(mode="after")
    def validate_observation_window(self):
        if self.observation_time_utc <= self.event_time_utc:
            raise ValueError("Время наблюдения должно быть позже публикации")
        elapsed = (self.observation_time_utc - self.event_time_utc).total_seconds() / 60
        if elapsed > self.observation_window_minutes:
            raise ValueError("Наблюдение выходит за заданное окно после публикации")
        return self


class MarketReactionResult(BaseModel):
    event_id: str
    symbol: str
    event_time_utc: datetime
    observation_time_utc: datetime
    elapsed_minutes: Decimal
    price_before: Decimal
    price_after: Decimal
    absolute_change: Decimal
    percentage_change: Decimal
    observed_direction: Literal["up", "down", "unchanged"]
    quote_convention: str
    interpretation_ru: str
    limitations: list[str]


def measure_market_reaction(request: MarketReactionRequest) -> MarketReactionResult:
    change = request.price_after - request.price_before
    pct = (change / request.price_before) * Decimal("100")
    direction = "up" if change > 0 else "down" if change < 0 else "unchanged"
    descriptions = {
        "up": "Цена инструмента выросла в пределах заданного окна наблюдения.",
        "down": "Цена инструмента снизилась в пределах заданного окна наблюдения.",
        "unchanged": "Изменение цены в пределах точности входных данных отсутствует.",
    }
    elapsed = Decimal(str(
        (request.observation_time_utc - request.event_time_utc).total_seconds()
    )) / Decimal("60")
    return MarketReactionResult(
        event_id=request.event_id,
        symbol=request.symbol,
        event_time_utc=request.event_time_utc,
        observation_time_utc=request.observation_time_utc,
        elapsed_minutes=elapsed,
        price_before=request.price_before,
        price_after=request.price_after,
        absolute_change=change,
        percentage_change=pct,
        observed_direction=direction,
        quote_convention=request.quote_convention,
        interpretation_ru=descriptions[direction],
        limitations=[
            "Наблюдаемое изменение не доказывает, что его причиной стало макрособытие.",
            "Результат зависит от источника котировок, типа цены, спреда, ликвидности и точности временных меток.",
            "Для сравнения событий необходимы одинаковые окна, единицы измерения и правила построения цен.",
            "Модуль не учитывает контрольную группу, рыночный бенчмарк, одновременные новости и позиционирование.",
            "Результат не является торговым сигналом или оценкой ожидаемой доходности.",
        ],
    )
