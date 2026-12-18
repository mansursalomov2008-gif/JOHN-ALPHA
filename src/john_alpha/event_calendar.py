"""Нормализация макрособытий и оценка временных окон событийного риска.

Модуль не загружает календарь из сети и не генерирует прогнозы.
События поступают от проверенного адаптера или аналитика.
"""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Importance = Literal["low", "medium", "high"]
EventStatus = Literal["scheduled", "released", "cancelled", "postponed"]


class EconomicEvent(BaseModel):
    """Нормализованное событие с обязательной временной зоной и происхождением."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=1, max_length=240)
    country_code: str = Field(min_length=2, max_length=3)
    currencies: list[str] = Field(min_length=1, max_length=8)
    category: str = Field(min_length=1, max_length=80)
    scheduled_at: datetime
    importance: Importance
    status: EventStatus = "scheduled"
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str
    actual: Decimal | None = None
    forecast: Decimal | None = None
    previous: Decimal | None = None
    unit: str | None = Field(default=None, max_length=40)
    release_period: str | None = Field(default=None, max_length=80)
    fetched_at_utc: datetime | None = None

    @field_validator("scheduled_at", "fetched_at_utc")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Дата и время должны содержать часовой пояс")
        return value.astimezone(UTC) if value is not None else None

    @field_validator("currencies")
    @classmethod
    def normalize_currencies(cls, values: list[str]) -> list[str]:
        normalized = list(dict.fromkeys(value.strip().upper() for value in values))
        if any(not value or len(value) != 3 for value in normalized):
            raise ValueError("Коды валют должны состоять из трёх букв")
        return normalized

    @field_validator("country_code")
    @classmethod
    def normalize_country(cls, value: str) -> str:
        normalized = value.strip().upper()
        if len(normalized) not in (2, 3) or not normalized.isalpha():
            raise ValueError("Некорректный код страны")
        return normalized

    @field_validator("source_url")
    @classmethod
    def require_http_source(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("source_url должен быть абсолютным HTTP(S) URL")
        return value


class EventRiskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[EconomicEvent] = Field(max_length=500)
    now_utc: datetime
    affected_currencies: list[str] = Field(default=["USD", "EUR"], min_length=1, max_length=8)
    minutes_before: int = Field(default=60, ge=0, le=10080)
    minutes_after: int = Field(default=30, ge=0, le=10080)
    minimum_importance: Importance = "high"

    @field_validator("now_utc")
    @classmethod
    def normalize_now(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("now_utc должен содержать часовой пояс")
        return value.astimezone(UTC)

    @field_validator("affected_currencies")
    @classmethod
    def normalize_affected(cls, values: list[str]) -> list[str]:
        normalized = list(dict.fromkeys(value.strip().upper() for value in values))
        if any(not value or len(value) != 3 for value in normalized):
            raise ValueError("Коды валют должны состоять из трёх букв")
        return normalized


class EventRiskItem(BaseModel):
    event_id: str
    title: str
    scheduled_at_utc: datetime
    minutes_until_event: Decimal
    importance: Importance
    matched_currencies: list[str]
    status: EventStatus
    source_name: str
    source_url: str
    risk_window_active: bool


class EventRiskResult(BaseModel):
    status: Literal["EVENT_RISK", "NO_MATCHING_EVENTS"]
    evaluated_at_utc: datetime
    affected_currencies: list[str]
    events_in_scope: int
    active_risk_windows: int
    events: list[EventRiskItem]
    assumptions: list[str]


def assess_event_risk(request: EventRiskRequest) -> EventRiskResult:
    """Filter supplied events by currency, importance and configured time window."""
    rank = {"low": 1, "medium": 2, "high": 3}
    now = request.now_utc
    currencies = set(request.affected_currencies)
    results: list[EventRiskItem] = []

    for event in request.events:
        if event.status in ("cancelled", "postponed"):
            continue
        matched = sorted(currencies.intersection(event.currencies))
        if not matched or rank[event.importance] < rank[request.minimum_importance]:
            continue
        minutes = Decimal(str((event.scheduled_at - now).total_seconds())) / Decimal("60")
        in_window = (
            Decimal(-request.minutes_after) <= minutes <= Decimal(request.minutes_before)
        )
        results.append(
            EventRiskItem(
                event_id=event.event_id,
                title=event.title,
                scheduled_at_utc=event.scheduled_at,
                minutes_until_event=minutes,
                importance=event.importance,
                matched_currencies=matched,
                status=event.status,
                source_name=event.source_name,
                source_url=event.source_url,
                risk_window_active=in_window,
            )
        )

    results.sort(key=lambda item: item.scheduled_at_utc)
    active = sum(item.risk_window_active for item in results)
    return EventRiskResult(
        status="EVENT_RISK" if active else "NO_MATCHING_EVENTS",
        evaluated_at_utc=now,
        affected_currencies=sorted(currencies),
        events_in_scope=len(results),
        active_risk_windows=active,
        events=results,
        assumptions=[
            "События предоставлены вызывающей стороной; автоматический календарный провайдер ещё не подключён.",
            "Времена нормализованы в UTC; исходное время должно содержать корректный часовой пояс.",
            "Окно риска — предупреждение по времени, а не прогноз направления или величины движения.",
            "Фактические значения, прогнозы и предыдущие значения не выводятся из расписания и остаются пустыми без источника.",
            "Отмена и перенос исключены из активной оценки; обновление статуса зависит от качества источника.",
        ],
    )


def calendar_source_catalog() -> list[dict[str, str]]:
    """Official schedule references; listing a URL does not imply ingestion."""
    return [
        {
            "source_id": "BLS",
            "name": "U.S. Bureau of Labor Statistics",
            "country_code": "US",
            "status": "REFERENCE_ONLY",
            "url": "https://www.bls.gov/schedule/",
            "coverage": "CPI, Employment Situation, PPI и другие релизы BLS",
        },
        {
            "source_id": "BEA",
            "name": "U.S. Bureau of Economic Analysis",
            "country_code": "US",
            "status": "REFERENCE_ONLY",
            "url": "https://www.bea.gov/news/schedule/",
            "coverage": "GDP, Personal Income and Outlays, trade и другие релизы BEA",
        },
        {
            "source_id": "FED",
            "name": "Federal Reserve",
            "country_code": "US",
            "status": "REFERENCE_ONLY",
            "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
            "coverage": "Заседания FOMC и публикации Федеральной резервной системы",
        },
        {
            "source_id": "ECB",
            "name": "European Central Bank",
            "country_code": "EU",
            "status": "REFERENCE_ONLY",
            "url": "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html",
            "coverage": "Заседания и пресс-конференции ЕЦБ",
        },
    ]
