"""Point-in-time macro dataset assembly without look-ahead bias."""
from datetime import UTC, datetime
import re

from pydantic import BaseModel, ConfigDict, Field

from john_alpha.macro_history import MacroObservation


class PointInTimeMacroDataset(BaseModel):
    """A reproducible as-of snapshot built from source vintage history."""

    model_config = ConfigDict(extra="forbid")
    as_of: datetime
    series_ids: list[str] = Field(min_length=1, max_length=50)
    observation_count: int = Field(ge=0)
    observations: list[MacroObservation]
    truncated: bool = False
    selection_rule: str = (
        "Для каждой серии, периода и источника выбрана последняя vintage_at, "
        "не превышающая as_of."
    )
    caveat: str = (
        "Результат отражает только сохранённые версии. Полнота истории и точность "
        "vintage зависят от поставщика; дата FRED не является временем релиза."
        " Если truncated=true, выборка обрезана и не должна использоваться как полный набор."
    )


def read_point_in_time_macro_dataset(
    database_url: str,
    *,
    as_of: datetime,
    series_ids: list[str],
    limit: int = 5000,
) -> PointInTimeMacroDataset:
    """Select the latest known vintage per series/period/source at an aware UTC cutoff."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL не настроен")
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of должен содержать часовой пояс")
    cutoff = as_of.astimezone(UTC)
    if not 1 <= limit <= 5000:
        raise ValueError("limit должен быть от 1 до 5000")
    if not 1 <= len(series_ids) <= 50:
        raise ValueError("Нужно указать от 1 до 50 макросерий")

    normalized: list[str] = []
    for item in series_ids:
        value = item.strip().upper()
        if not value or not re.fullmatch(r"[A-Z0-9_.-]+", value):
            raise ValueError("Некорректный идентификатор макросерии")
        if value not in normalized:
            normalized.append(value)

    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Установите зависимости проекта, включая psycopg") from exc

    query = """
        SELECT series_id, observation_period, value, unit, source_name,
               source_url, vintage_at, retrieved_at
        FROM (
            SELECT DISTINCT ON (series_id, observation_period, source_name)
                   series_id, observation_period, value, unit, source_name,
                   source_url, vintage_at, retrieved_at
            FROM macro_observations
            WHERE series_id = ANY(%s) AND vintage_at <= %s
            ORDER BY series_id, observation_period, source_name, vintage_at DESC
        ) AS point_in_time
        ORDER BY series_id, observation_period, source_name
        LIMIT %s
    """
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            # Fetch one extra row to detect truncation instead of silently returning
            # a partial dataset that downstream analytics could mistake as complete.
            cursor.execute(query, (normalized, cutoff, limit + 1))
            rows = cursor.fetchall()

    truncated = len(rows) > limit
    rows = rows[:limit]
    observations = [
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
    return PointInTimeMacroDataset(
        as_of=cutoff,
        series_ids=normalized,
        observation_count=len(observations),
        observations=observations,
        truncated=truncated,
    )
