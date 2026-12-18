"""Read-only adapter for official ECB Data Portal SDMX CSV observations."""
import csv
from decimal import Decimal, InvalidOperation
from datetime import UTC, datetime
from io import StringIO
from typing import Any

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict


ECB_ENDPOINT = "https://data-api.ecb.europa.eu/service/data"
SERIES = {
    "EURUSD_REFERENCE": {
        "flow": "EXR",
        "key": "D.USD.EUR.SP00.A",
        "label": "Справочный курс ЕЦБ: долларов США за 1 евро",
        "frequency": "Daily",
        "units": "USD per EUR",
        "source": "European Central Bank",
        "interpretation": "Справочный курс, не исполнимая котировка брокера; это USD за EUR, не bid/ask EUR/USD.",
    },
    "EURO_AREA_HICP_YOY": {
        "flow": "HICP",
        "key": "M.U2.N.000000.4D0.ANR",
        "label": "HICP еврозоны: годовой темп инфляции",
        "frequency": "Monthly",
        "units": "Percent change year over year",
        "source": "Eurostat, distributed via ECB Data Portal",
        "interpretation": "Годовой темп изменения HICP; не месячный темп и не индекс цен.",
    },
    "ECB_DEPOSIT_RATE": {
        "flow": "FM",
        "key": "D.U2.EUR.4F.KR.DFR.LEV",
        "label": "Ставка депозитного механизма ECB",
        "frequency": "Daily",
        "units": "Percent per annum",
        "source": "European Central Bank",
        "interpretation": "Официальная ставка депозитного механизма; не рыночная ставка денежного рынка.",
    },
}


class EcbObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: str
    value: Decimal


class EcbSeriesResult(BaseModel):
    key: str
    flow: str
    series_key: str
    label: str
    frequency: str
    units: str
    source: str
    interpretation: str
    observations: list[EcbObservation]
    latest_value: Decimal | None
    latest_date: str | None
    change_from_previous: Decimal | None


class EcbMacroOverview(BaseModel):
    provider: str = "ECB Data Portal SDMX"
    retrieved_at_utc: datetime
    status: str
    series: list[EcbSeriesResult]
    caveats: list[str]


class EcbDataError(RuntimeError):
    """ECB returned invalid or unusable data."""


def _parse_csv_series(series_name: str, csv_text: str) -> EcbSeriesResult:
    meta = SERIES[series_name]
    try:
        reader = csv.DictReader(StringIO(csv_text))
        if not reader.fieldnames or "TIME_PERIOD" not in reader.fieldnames or "OBS_VALUE" not in reader.fieldnames:
            raise EcbDataError(f"ECB CSV missing TIME_PERIOD or OBS_VALUE for {meta['flow']}")
        observations: list[EcbObservation] = []
        for row in reader:
            raw_date = row.get("TIME_PERIOD")
            raw_value = row.get("OBS_VALUE")
            if not raw_date or raw_value in (None, "", "."):
                continue
            try:
                value = Decimal(raw_value)
            except (InvalidOperation, ValueError) as exc:
                raise EcbDataError(f"Invalid numeric value for {meta['flow']}:{meta['key']}") from exc
            if not value.is_finite():
                raise EcbDataError(f"Non-finite numeric value for {meta['flow']}:{meta['key']}")
            observations.append(EcbObservation(date=raw_date, value=value))
    except csv.Error as exc:
        raise EcbDataError(f"Invalid CSV for {meta['flow']}:{meta['key']}") from exc

    observations.sort(key=lambda item: item.date, reverse=True)
    latest = observations[0] if observations else None
    previous = observations[1] if len(observations) > 1 else None
    return EcbSeriesResult(
        key=series_name,
        flow=meta["flow"],
        series_key=meta["key"],
        label=meta["label"],
        frequency=meta["frequency"],
        units=meta["units"],
        source=meta["source"],
        interpretation=meta["interpretation"],
        observations=observations,
        latest_value=latest.value if latest else None,
        latest_date=latest.date if latest else None,
        change_from_previous=(latest.value - previous.value) if latest and previous else None,
    )


async def fetch_ecb_macro_overview(
    *,
    client: httpx.AsyncClient | None = None,
) -> EcbMacroOverview:
    """Fetch bounded recent ECB observations; no API key or credential is required."""
    owned_client = client is None
    http = client or httpx.AsyncClient(timeout=20.0)
    results: list[EcbSeriesResult] = []
    try:
        for name, meta in SERIES.items():
            response = await http.get(
                f"{ECB_ENDPOINT}/{meta['flow']}/{meta['key']}",
                params={"lastNObservations": 5, "format": "csvdata"},
                headers={"Accept": "text/csv"},
            )
            if response.status_code >= 400:
                raise EcbDataError(
                    f"ECB request failed for {meta['flow']}:{meta['key']} (HTTP {response.status_code})"
                )
            results.append(_parse_csv_series(name, response.text))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Не удалось получить данные от ECB Data Portal.") from exc
    except EcbDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        if owned_client:
            await http.aclose()

    return EcbMacroOverview(
        retrieved_at_utc=datetime.now(UTC),
        status="partial" if any(not item.observations for item in results) else "connected",
        series=results,
        caveats=[
            "Источник — ECB Data Portal SDMX; каждое наблюдение содержит период и исходное значение.",
            "Справочный курс ECB USD per EUR не является брокерской котировкой EUR/USD и не содержит bid/ask.",
            "Для сравнения с EUR/USD может потребоваться математическая инверсия курса; не смешивайте разные конвенции котирования.",
            "HICP — годовой темп инфляции Eurostat, распространяемый через ECB Data Portal.",
            "Частоты рядов различаются; дата наблюдения не всегда равна дате публикации.",
            "Эти данные не являются торговым сигналом и не заменяют проверку календаря публикаций.",
        ],
    )
