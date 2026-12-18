"""Read-only FRED observations adapter with explicit provenance and no proxy relabeling."""
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
import os
from typing import Any

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


FRED_ENDPOINT = "https://api.stlouisfed.org/fred/series/observations"
SERIES = {
    "REAL_GDP": {"series_id": "GDPC1", "label": "Реальный ВВП США", "units": "Billions of chained dollars", "frequency": "Quarterly"},
    "CPI": {"series_id": "CPIAUCSL", "label": "ИПЦ США", "units": "Index 1982-84=100", "frequency": "Monthly"},
    "FED_FUNDS": {"series_id": "FEDFUNDS", "label": "Эффективная ставка федеральных фондов", "units": "Percent", "frequency": "Monthly"},
    "US10Y": {"series_id": "DGS10", "label": "Доходность 10-летних казначейских облигаций США", "units": "Percent", "frequency": "Daily"},
    "USD_BROAD": {"series_id": "DTWEXBGS", "label": "Широкий торгово-взвешенный индекс доллара США", "units": "Index", "frequency": "Daily"},
}


class FredObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str
    label: str
    observation_date: str
    value: Decimal
    units: str
    frequency: str
    source: str = "Federal Reserve Bank of St. Louis — FRED"


class FredSeriesResult(BaseModel):
    key: str
    series_id: str
    label: str
    frequency: str
    units: str
    observations: list[FredObservation]
    latest_value: Decimal | None
    latest_date: str | None
    change_from_previous: Decimal | None
    yoy_change_percent: Decimal | None = None
    yoy_base_date: str | None = None


class FredMacroOverview(BaseModel):
    provider: str = "FRED"
    retrieved_at_utc: datetime
    status: str
    series: list[FredSeriesResult]
    caveats: list[str]


class FredDataError(RuntimeError):
    """FRED returned an error or an unusable response."""


def _parse_series(key: str, payload: dict[str, Any]) -> FredSeriesResult:
    meta = SERIES[key]
    raw = payload.get("observations")
    if not isinstance(raw, list):
        raise FredDataError(f"FRED response for {meta['series_id']} has no observations list")

    observations: list[FredObservation] = []
    for item in raw:
        raw_value = item.get("value")
        if raw_value in (None, ".", ""):
            continue
        try:
            value = Decimal(str(raw_value))
        except (InvalidOperation, ValueError) as exc:
            raise FredDataError(f"Invalid numeric value in {meta['series_id']}") from exc
        date = item.get("date")
        if not isinstance(date, str) or len(date) != 10:
            raise FredDataError(f"Invalid observation date in {meta['series_id']}")
        observations.append(FredObservation(
            series_id=meta["series_id"],
            label=meta["label"],
            observation_date=date,
            value=value,
            units=meta["units"],
            frequency=meta["frequency"],
        ))

    observations.sort(key=lambda x: x.observation_date, reverse=True)
    latest = observations[0] if observations else None
    previous = observations[1] if len(observations) > 1 else None
    yoy_change_percent = None
    yoy_base_date = None
    if latest and key in {"CPI", "REAL_GDP"}:
        from datetime import date

        latest_period = date.fromisoformat(latest.observation_date)
        try:
            prior_year_period = latest_period.replace(year=latest_period.year - 1)
        except ValueError:
            prior_year_period = latest_period.replace(year=latest_period.year - 1, day=28)
        prior_year = next(
            (item for item in observations if item.observation_date == prior_year_period.isoformat()),
            None,
        )
        if prior_year and prior_year.value != 0:
            yoy_change_percent = ((latest.value / prior_year.value) - Decimal("1")) * Decimal("100")
            yoy_base_date = prior_year.observation_date
    return FredSeriesResult(
        key=key,
        series_id=meta["series_id"],
        label=meta["label"],
        frequency=meta["frequency"],
        units=meta["units"],
        observations=observations,
        latest_value=latest.value if latest else None,
        latest_date=latest.observation_date if latest else None,
        change_from_previous=(latest.value - previous.value) if latest and previous else None,
        yoy_change_percent=yoy_change_percent,
        yoy_base_date=yoy_base_date,
    )


async def fetch_fred_macro_overview(
    api_key: str | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> FredMacroOverview:
    """Fetch recent official FRED observations; credentials never appear in output."""
    key = (api_key or os.getenv("FRED_API_KEY") or "").strip()
    if not key:
        raise HTTPException(status_code=503, detail="FRED_API_KEY не настроен.")

    owned_client = client is None
    http = client or httpx.AsyncClient(timeout=15.0)
    results: list[FredSeriesResult] = []
    try:
        for name, meta in SERIES.items():
            limit = 13 if name == "CPI" else 5 if name == "REAL_GDP" else 2
            response = await http.get(
                FRED_ENDPOINT,
                params={
                    "series_id": meta["series_id"],
                    "api_key": key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": limit,
                },
            )
            if response.status_code >= 400:
                raise FredDataError(f"FRED request failed for {meta['series_id']} (HTTP {response.status_code})")
            try:
                results.append(_parse_series(name, response.json()))
            except (ValueError, TypeError) as exc:
                raise FredDataError(f"FRED returned invalid JSON for {meta['series_id']}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Не удалось получить данные от FRED.") from exc
    except FredDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        if owned_client:
            await http.aclose()

    return FredMacroOverview(
        retrieved_at_utc=datetime.now(UTC),
        status="partial" if any(not item.observations for item in results) else "connected",
        series=results,
        caveats=[
            "Источник: FRED; значения и даты наблюдений возвращаются без подмены источника.",
            "Широкий торгово-взвешенный индекс доллара DTWEXBGS не является индексом DXY.",
            "Годовое изменение CPI и реального GDP рассчитывается только при наличии наблюдения за тот же период предыдущего года.",
            "GDP, CPI и ставки имеют разную частоту публикации; сравнивайте даты и лаги.",
            "Данные FRED не заменяют котировки EUR/USD и не являются торговым сигналом.",
        ],
    )
