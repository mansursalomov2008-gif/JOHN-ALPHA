"""PostgreSQL persistence for auditable macroeconomic observations.

The repository is deliberately explicit: no connection is attempted unless DATABASE_URL
is configured, and every row retains source and observation-vintage metadata.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
import os
import json
from typing import Any

from pydantic import BaseModel, ConfigDict


class MacroObservationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_id: str
    observation_date: date
    value: Decimal | None
    realtime_start: date
    realtime_end: date
    source: str = "FRED"
    retrieved_at: datetime


class ECBObservationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_key: str
    period: str
    value: Decimal | None
    dimensions: dict[str, str]
    source: str = "ECB"
    retrieved_at: datetime


class StorageNotConfigured(RuntimeError):
    """Raised when persistence is requested without a database URL."""


class PostgresMacroRepository:
    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")

    def _connect(self) -> Any:
        if not self.database_url:
            raise StorageNotConfigured("DATABASE_URL is not configured")
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("Install the project database extra to use PostgreSQL") from exc
        return psycopg.connect(self.database_url)

    def initialize(self) -> None:
        """Create the idempotent observation table and supporting indexes."""
        ddl = """
        CREATE TABLE IF NOT EXISTS macro_observations (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            series_id TEXT NOT NULL,
            observation_date DATE NOT NULL,
            value NUMERIC,
            realtime_start DATE NOT NULL,
            realtime_end DATE NOT NULL,
            source TEXT NOT NULL,
            retrieved_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_macro_observation_vintage UNIQUE
              (series_id, observation_date, realtime_start, source)
        );
        CREATE INDEX IF NOT EXISTS ix_macro_observations_series_date
          ON macro_observations (series_id, observation_date);
        CREATE TABLE IF NOT EXISTS ecb_observations (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            series_key TEXT NOT NULL,
            period TEXT NOT NULL,
            value NUMERIC,
            dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
            source TEXT NOT NULL,
            retrieved_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_ecb_observation UNIQUE (series_key, period, source)
        );
        CREATE INDEX IF NOT EXISTS ix_ecb_observations_series_period
          ON ecb_observations (series_key, period);
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)

    def upsert_many(self, records: list[MacroObservationRecord]) -> int:
        """Insert observations idempotently; return number of input records processed."""
        if not records:
            return 0
        sql = """
        INSERT INTO macro_observations
          (series_id, observation_date, value, realtime_start, realtime_end, source, retrieved_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (series_id, observation_date, realtime_start, source)
        DO UPDATE SET value = EXCLUDED.value,
                      realtime_end = EXCLUDED.realtime_end,
                      retrieved_at = EXCLUDED.retrieved_at
        """
        rows = [(
            r.series_id, r.observation_date, r.value, r.realtime_start,
            r.realtime_end, r.source, r.retrieved_at.astimezone(timezone.utc),
        ) for r in records]
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(sql, rows)
        return len(rows)

    def upsert_ecb_many(self, records: list[ECBObservationRecord]) -> int:
        """Persist ECB periods as text to preserve daily/monthly/quarterly frequencies."""
        if not records:
            return 0
        sql = """
        INSERT INTO ecb_observations
          (series_key, period, value, dimensions, source, retrieved_at)
        VALUES (%s, %s, %s, %s::jsonb, %s, %s)
        ON CONFLICT (series_key, period, source)
        DO UPDATE SET value = EXCLUDED.value,
                      dimensions = EXCLUDED.dimensions,
                      retrieved_at = EXCLUDED.retrieved_at
        """
        rows = [
            (
                r.series_key, r.period, r.value, json.dumps(r.dimensions), r.source,
                r.retrieved_at.astimezone(timezone.utc),
            ) for r in records
        ]
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(sql, rows)
        return len(rows)

    def count(self, series_id: str | None = None) -> int:
        query = "SELECT COUNT(*) FROM macro_observations"
        params: tuple[Any, ...] = ()
        if series_id:
            query += " WHERE series_id = %s"
            params = (series_id,)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
        return int(row[0])

    def health(self) -> dict[str, str]:
        if not self.database_url:
            return {"state": "unconfigured", "detail": "DATABASE_URL is not configured"}
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            return {"state": "connected", "detail": "PostgreSQL connection verified"}
        except Exception as exc:
            return {"state": "degraded", "detail": f"Database connection failed: {type(exc).__name__}"}
