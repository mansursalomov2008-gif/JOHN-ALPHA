"""Quality and freshness checks for normalized market data."""
from datetime import UTC, datetime, timedelta

from john_alpha.market_data.models import MarketQuote


def quote_age(quote: MarketQuote, *, now: datetime | None = None) -> timedelta:
    evaluated_at = now or datetime.now(UTC)
    if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    evaluated_at = evaluated_at.astimezone(UTC)
    if quote.timestamp > evaluated_at:
        raise ValueError("quote timestamp cannot be in the future")
    return evaluated_at - quote.timestamp

def is_quote_fresh(quote: MarketQuote, *, max_age: timedelta, now: datetime | None = None) -> bool:
    if max_age < timedelta(0):
        raise ValueError("max_age must not be negative")
    return quote_age(quote, now=now) <= max_age
