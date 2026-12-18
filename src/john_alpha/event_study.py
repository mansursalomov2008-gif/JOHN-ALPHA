"""Описательное event study по фиксированным окнам после публикации."""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class EventStudyObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    minutes_after: int = Field(gt=0, le=10080)
    instrument_price: Decimal = Field(gt=0)
    benchmark_price: Decimal | None = Field(default=None, gt=0)


class EventStudyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=160)
    symbol: str = Field(min_length=1, max_length=32)
    event_time_utc: datetime
    instrument_price_before: Decimal = Field(gt=0)
    benchmark_symbol: str | None = Field(default=None, min_length=1, max_length=32)
    benchmark_price_before: Decimal | None = Field(default=None, gt=0)
    quote_convention: str = Field(min_length=1, max_length=80)
    data_source: str = Field(min_length=1, max_length=160)
    observations: list[EventStudyObservation] = Field(min_length=1, max_length=32)

    @field_validator("event_time_utc")
    @classmethod
    def normalize_event_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Время события должно содержать часовой пояс")
        return value.astimezone(UTC)

    @field_validator("symbol", "benchmark_symbol")
    @classmethod
    def normalize_symbols(cls, value):
        return value.strip().upper() if value else value

    @model_validator(mode="after")
    def validate_observations(self):
        windows = [item.minutes_after for item in self.observations]
        if windows != sorted(set(windows)):
            raise ValueError("Окна наблюдения должны быть уникальными и идти по возрастанию")
        if (self.benchmark_symbol is None) != (self.benchmark_price_before is None):
            raise ValueError("Для benchmark одновременно укажите тикер и базовую цену")
        if self.benchmark_symbol:
            if any(item.benchmark_price is None for item in self.observations):
                raise ValueError("Для каждого окна требуется цена benchmark")
        elif any(item.benchmark_price is not None for item in self.observations):
            raise ValueError("Цены benchmark переданы без benchmark_symbol")
        return self


class EventStudyWindowResult(BaseModel):
    minutes_after: int
    instrument_price: Decimal
    instrument_return_percent: Decimal
    benchmark_return_percent: Decimal | None
    benchmark_adjusted_return_percentage_points: Decimal | None


class EventStudyResult(BaseModel):
    event_id: str
    symbol: str
    benchmark_symbol: str | None
    event_time_utc: datetime
    data_source: str
    quote_convention: str
    windows: list[EventStudyWindowResult]
    interpretation_ru: str
    limitations: list[str]


def run_event_study(request: EventStudyRequest) -> EventStudyResult:
    results = []
    for observation in request.observations:
        instrument_return = (
            observation.instrument_price / request.instrument_price_before - Decimal("1")
        ) * Decimal("100")
        benchmark_return = None
        adjusted = None
        if request.benchmark_price_before is not None:
            assert observation.benchmark_price is not None
            benchmark_return = (
                observation.benchmark_price / request.benchmark_price_before - Decimal("1")
            ) * Decimal("100")
            adjusted = instrument_return - benchmark_return
        results.append(EventStudyWindowResult(
            minutes_after=observation.minutes_after,
            instrument_price=observation.instrument_price,
            instrument_return_percent=instrument_return,
            benchmark_return_percent=benchmark_return,
            benchmark_adjusted_return_percentage_points=adjusted,
        ))
    return EventStudyResult(
        event_id=request.event_id,
        symbol=request.symbol,
        benchmark_symbol=request.benchmark_symbol,
        event_time_utc=request.event_time_utc,
        data_source=request.data_source,
        quote_convention=request.quote_convention,
        windows=results,
        interpretation_ru=(
            "Показаны наблюдаемые доходности по окнам после публикации. "
            "Benchmark-adjusted return — арифметическая разница доходностей, не причинный эффект."
        ),
        limitations=[
            "Расчёт использует предоставленные цены и не загружает рыночные данные самостоятельно.",
            "Нужны синхронизированные временные метки, сопоставимый тип цены и проверенная методика baseline.",
            "Benchmark-adjusted return не является полноценной abnormal return моделью и не доказывает причинность.",
            "Не учтены bid/ask spread, комиссии, проскальзывание, одновременные новости и рыночное позиционирование.",
            "Статистическая значимость не оценивается; для неё нужна выборка событий и контрольные периоды.",
        ],
    )
