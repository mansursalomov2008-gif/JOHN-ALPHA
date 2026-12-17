"""Canonical market-data models."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProviderState(StrEnum):
    ACTIVE = "active"
    DEGRADED = "degraded"
    UNCONFIGURED = "unconfigured"
    DISABLED = "disabled"


class ProviderStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    state: ProviderState
    instruments: list[str] = Field(default_factory=list)
    history_years_target: int = 10
    notes: str


class MarketQuote(BaseModel):
    """Normalized top-of-book quote. All timestamps must be timezone-aware."""

    model_config = ConfigDict(extra="forbid")

    symbol: str
    bid: float = Field(gt=0)
    ask: float = Field(gt=0)
    timestamp: datetime
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str
    currency: str | None = None

    @field_validator("timestamp", "retrieved_at")
    @classmethod
    def require_aware_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)

    @field_validator("symbol", "source")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be empty")
        return value

    @model_validator(mode="after")
    def validate_market_quote(self) -> "MarketQuote":
        if self.ask < self.bid:
            raise ValueError("ask must be greater than or equal to bid")
        if self.timestamp > self.retrieved_at:
            raise ValueError("quote timestamp cannot be in the future")
        return self

    @property
    def spread(self) -> float:
        return self.ask - self.bid

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2
