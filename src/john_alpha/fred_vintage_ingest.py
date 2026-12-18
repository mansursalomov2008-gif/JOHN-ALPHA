"""Point-in-time FRED/ALFRED vintage ingestion into the append-only macro store.

FRED exposes vintage dates at date granularity. They are not exact release
timestamps; this adapter records midnight UTC as a date marker and says so.
"""
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from john_alpha.fred_macro import FRED_ENDPOINT, SERIES
from john_alpha.macro_history import (
    MacroObservation,
    MacroObservationBatch,
    MacroObservationIngestResult,
    persist_macro_observations,
)

FRED_SOURCE = "Federal Reserve Bank of St. Louis — FRED/ALFRED"
MAX_FRED_ROWS = 100_000
PERSIST_BATCH_SIZE = 500


class FredVintageError(RuntimeError):
    """FRED vintage response cannot safely be persisted."""


def _observation_period(raw_date: str, frequency: str) -> str:
    try:
        parsed = date.fromisoformat(raw_date)
    except (TypeError, ValueError) as exc:
        raise FredVintageError("FRED вернул некорректную дату наблюдения.") from exc
    if frequency == "Monthly":
        return parsed.strftime("%Y-%m")
    if frequency == "Quarterly":
        quarter = ((parsed.month - 1) // 3) + 1
        return f"{parsed.year}-Q{quarter}"
    return parsed.isoformat()


def parse_fred_vintage_payload(
    series_key: str,
    payload: dict[str, Any],
    *,
    retrieved_at: datetime | None = None,
) -> list[MacroObservation]:
    """Convert FRED output_type=3 rows to validated source-vintage observations."""
    if series_key not in SERIES:
        raise ValueError("Неизвестная серия FRED.")
    rows = payload.get("observations")
    if not isinstance(rows, list):
        raise FredVintageError("В ответе FRED отсутствует список observations.")
    if len(rows) > MAX_FRED_ROWS:
        raise FredVintageError("Ответ FRED превышает безопасный лимит строк.")
    meta = SERIES[series_key]
    fetched_at = retrieved_at or datetime.now(UTC)
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("retrieved_at должен содержать часовой пояс.")
    fetched_at = fetched_at.astimezone(UTC)

    parsed: list[MacroObservation] = []
    seen: set[tuple[str, str, datetime]] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise FredVintageError("Некорректная строка FRED.")
        raw_value = row.get("value")
        if raw_value in (None, "", "."):
            continue
        try:
            value = Decimal(str(raw_value))
        except (InvalidOperation, ValueError) as exc:
            raise FredVintageError("FRED вернул нечисловое значение.") from exc
        if not value.is_finite():
            raise FredVintageError("FRED вернул бесконечное или NaN значение.")

        observation_date = row.get("date")
        period = _observation_period(observation_date, meta["frequency"])
        # output_type=3 supplies the real-time start for each new/revised value.
        # This is a date-level availability marker, not a publication time-of-day.
        vintage_date = row.get("realtime_start")
        try:
            vintage_at = datetime.combine(date.fromisoformat(vintage_date), datetime.min.time(), UTC)
        except (TypeError, ValueError) as exc:
            raise FredVintageError(
                "FRED не вернул корректный realtime_start; точку публикации нельзя восстановить."
            ) from exc

        identity = (meta["series_id"], period, vintage_at)
        if identity in seen:
            raise FredVintageError("FRED вернул дублирующую версию серии/периода/даты.")
        seen.add(identity)
        parsed.append(MacroObservation(
            series_id=meta["series_id"],
            observation_period=period,
            value=value,
            unit=meta["units"],
            source_name=f"{FRED_SOURCE} ({meta['series_id']})",
            source_url=f"https://fred.stlouisfed.org/series/{meta['series_id']}",
            vintage_at=vintage_at,
            retrieved_at=fetched_at,
        ))
    return parsed


async def fetch_fred_vintage_observations(
    series_key: str,
    api_key: str,
    observation_start: date,
    observation_end: date,
    *,
    client: httpx.AsyncClient | None = None,
) -> list[MacroObservation]:
    """Fetch FRED output_type=3 (new/revised values by vintage date), not latest-only data."""
    if series_key not in SERIES:
        raise ValueError("Неизвестная серия FRED.")
    if not api_key.strip():
        raise ValueError("FRED_API_KEY не настроен.")
    if observation_start > observation_end:
        raise ValueError("Начало периода позже окончания.")
    owned_client = client is None
    http = client or httpx.AsyncClient(timeout=45.0)
    try:
        response = await http.get(
            FRED_ENDPOINT,
            params={
                "series_id": SERIES[series_key]["series_id"],
                "api_key": api_key,
                "file_type": "json",
                "output_type": 3,
                "observation_start": observation_start.isoformat(),
                "observation_end": observation_end.isoformat(),
                "sort_order": "asc",
                "limit": MAX_FRED_ROWS,
            },
        )
        if response.status_code >= 400:
            raise FredVintageError(f"FRED вернул HTTP {response.status_code}.")
        try:
            payload = response.json()
        except ValueError as exc:
            raise FredVintageError("FRED вернул некорректный JSON.") from exc
        count = payload.get("count")
        if isinstance(count, int) and count > MAX_FRED_ROWS:
            raise FredVintageError("История превышает лимит одной загрузки; разделите диапазон дат.")
        return parse_fred_vintage_payload(series_key, payload)
    except httpx.HTTPError as exc:
        raise FredVintageError("Не удалось подключиться к FRED.") from exc
    finally:
        if owned_client:
            await http.aclose()


async def ingest_fred_vintage_history(
    series_key: str,
    api_key: str,
    database_url: str,
    observation_start: date,
    observation_end: date,
    *,
    client: httpx.AsyncClient | None = None,
) -> MacroObservationIngestResult:
    """Fetch and persist FRED vintages in bounded database batches."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL не настроен.")
    observations = await fetch_fred_vintage_observations(
        series_key, api_key, observation_start, observation_end, client=client
    )
    if not observations:
        return MacroObservationIngestResult(
            status="no_data",
            received=0,
            inserted=0,
            already_present=0,
            storage="postgresql",
            message_ru="FRED не вернул наблюдений за указанный диапазон; записей не добавлено.",
        )

    inserted = 0
    already_present = 0
    for start in range(0, len(observations), PERSIST_BATCH_SIZE):
        batch = MacroObservationBatch(
            observations=observations[start:start + PERSIST_BATCH_SIZE]
        )
        result = persist_macro_observations(batch, database_url)
        inserted += result.inserted
        already_present += result.already_present
    return MacroObservationIngestResult(
        status="stored",
        received=len(observations),
        inserted=inserted,
        already_present=already_present,
        storage="postgresql",
        message_ru=(
            "Версии FRED/ALFRED сохранены. vintage_at отражает дату доступности "
            "с точностью до календарного дня, не точное время публикации."
        ),
    )
