"""Validated, provenance-preserving macro observation history ingestion."""
from datetime import UTC, datetime
from decimal import Decimal
import re
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


_PERIOD = re.compile(r"^\d{4}-(?:\d{2}|Q[1-4]|\d{2}-\d{2})$")


class MacroObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_id: str = Field(min_length=1, max_length=80)
    observation_period: str = Field(min_length=4, max_length=10)
    value: Decimal
    unit: str = Field(min_length=1, max_length=40)
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str = Field(min_length=8, max_length=500)
    vintage_at: datetime
    retrieved_at: datetime

    @field_validator("series_id")
    @classmethod
    def normalize_series(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized or not re.fullmatch(r"[A-Z0-9_.-]+", normalized):
            raise ValueError("series_id допускает только A-Z, цифры, _, ., -")
        return normalized

    @field_validator("observation_period")
    @classmethod
    def validate_period(cls, value: str) -> str:
        if not _PERIOD.fullmatch(value):
            raise ValueError("Период должен быть YYYY-MM, YYYY-Qn или YYYY-MM-DD")
        if re.fullmatch(r"\d{4}-Q[1-4]", value):
            return value
        date_format = "%Y-%m" if len(value) == 7 else "%Y-%m-%d"
        try:
            datetime.strptime(value, date_format)
        except ValueError as exc:
            raise ValueError("Период содержит недопустимую дату") from exc
        return value

    @field_validator("value")
    @classmethod
    def finite_value(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("Значение должно быть конечным числом")
        return value

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("source_url должен быть абсолютным HTTP(S) URL")
        return value

    @field_validator("vintage_at", "retrieved_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Временная метка должна содержать часовой пояс")
        return value.astimezone(UTC)


class MacroObservationBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observations: list[MacroObservation] = Field(min_length=1, max_length=500)

    @field_validator("observations")
    @classmethod
    def unique_vintages(cls, values: list[MacroObservation]) -> list[MacroObservation]:
        keys = [
            (item.series_id, item.observation_period, item.vintage_at, item.source_name)
            for item in values
        ]
        if len(keys) != len(set(keys)):
            raise ValueError("Пакет содержит повторяющиеся версии одного наблюдения")
        return values


class MacroObservationIngestResult(BaseModel):
    status: str
    received: int
    inserted: int
    already_present: int
    storage: str
    message_ru: str


def persist_macro_observations(batch: MacroObservationBatch, database_url: str) -> MacroObservationIngestResult:
    """Persist immutable source vintages in PostgreSQL; requires an applied SQL migration."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL не настроен")
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - packaging failure path
        raise RuntimeError("Установите зависимости проекта, включая psycopg") from exc

    inserted = 0
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            for item in batch.observations:
                cursor.execute(
                    """
                    INSERT INTO macro_observations (
                        series_id, observation_period, value, unit, source_name,
                        source_url, vintage_at, retrieved_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (series_id, observation_period, vintage_at, source_name)
                    DO NOTHING
                    """,
                    (
                        item.series_id, item.observation_period, item.value, item.unit,
                        item.source_name, item.source_url, item.vintage_at, item.retrieved_at,
                    ),
                )
                inserted += cursor.rowcount
    already_present = len(batch.observations) - inserted
    return MacroObservationIngestResult(
        status="stored",
        received=len(batch.observations),
        inserted=inserted,
        already_present=already_present,
        storage="postgresql",
        message_ru=(
            "Исторические версии сохранены без перезаписи ранее загруженных vintages."
        ),
    )



def read_macro_observations(
    database_url: str,
    *,
    series_id: str | None = None,
    start_period: str | None = None,
    end_period: str | None = None,
    limit: int = 500,
) -> list[MacroObservation]:
    """Read stored macro vintages with parameterized filters and stable ordering."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL не настроен")
    if not 1 <= limit <= 1000:
        raise ValueError("limit должен быть от 1 до 1000")

    filters: list[str] = []
    params: list[object] = []
    if series_id is not None:
        normalized = series_id.strip().upper()
        if not normalized or not re.fullmatch(r"[A-Z0-9_.-]+", normalized):
            raise ValueError("Некорректный идентификатор макросерии")
        filters.append("series_id = %s")
        params.append(normalized)
    for field, period in (("observation_period >=", start_period), ("observation_period <=", end_period)):
        if period is not None:
            # Reuse the same calendar/quarter validation as ingestion.
            MacroObservation.model_validate({
                "series_id": "VALIDATION",
                "observation_period": period,
                "value": "0",
                "unit": "validation",
                "source_name": "validation",
                "source_url": "https://example.com/",
                "vintage_at": datetime.now(UTC),
                "retrieved_at": datetime.now(UTC),
            })
            filters.append(f"{field} %s")
            params.append(period)

    where = f"WHERE {' AND '.join(filters)}" if filters else ""
    params.append(limit)
    query = f"""
        SELECT series_id, observation_period, value, unit, source_name,
               source_url, vintage_at, retrieved_at
        FROM macro_observations
        {where}
        ORDER BY series_id ASC, observation_period ASC, vintage_at ASC, source_name ASC
        LIMIT %s
    """
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Установите зависимости проекта, включая psycopg") from exc

    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()

    return [
        MacroObservation(
            series_id=row[0],
            observation_period=row[1],
            value=row[2],
            unit=row[3],
            source_name=row[4],
            source_url=row[5],
            vintage_at=row[6],
            retrieved_at=row[7],
        )
        for row in rows
    ]
