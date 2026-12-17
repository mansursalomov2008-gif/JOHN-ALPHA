"""FRED and ECB ingestion orchestration."""
from datetime import date, datetime, timezone

from john_alpha.market_data.ecb import ECBClient
from john_alpha.market_data.fred import FredClient
from john_alpha.market_data.storage import (
    ECBObservationRecord,
    MacroObservationRecord,
    PostgresMacroRepository,
)


def ingest_fred_series(
    series_id: str,
    *,
    start: date | None = None,
    end: date | None = None,
    client: FredClient | None = None,
    repository: PostgresMacroRepository | None = None,
) -> int:
    """Fetch a FRED series and persist observations with vintage provenance."""
    fred = client or FredClient()
    repo = repository or PostgresMacroRepository()
    fetched_at = datetime.now(timezone.utc)
    observations = fred.get_observations(
        series_id, observation_start=start, observation_end=end,
    )
    records = [MacroObservationRecord(
        series_id=item.series_id,
        observation_date=item.observation_date,
        value=item.value,
        realtime_start=item.realtime_start,
        realtime_end=item.realtime_end,
        source="FRED",
        retrieved_at=fetched_at,
    ) for item in observations]
    return repo.upsert_many(records)


def ingest_ecb_series(
    flow_ref: str,
    series_key: str,
    *,
    start_period: str | None = None,
    end_period: str | None = None,
    include_history: bool = False,
    client: ECBClient | None = None,
    repository: PostgresMacroRepository | None = None,
) -> int:
    """Fetch ECB observations and persist their native frequency period strings."""
    ecb = client or ECBClient()
    repo = repository or PostgresMacroRepository()
    fetched_at = datetime.now(timezone.utc)
    observations = ecb.get_observations(
        flow_ref,
        series_key,
        start_period=start_period,
        end_period=end_period,
        include_history=include_history,
    )
    records = [ECBObservationRecord(
        series_key=item.series_key,
        period=item.period,
        value=item.value,
        dimensions=item.dimensions,
        source="ECB",
        retrieved_at=fetched_at,
    ) for item in observations]
    return repo.upsert_ecb_many(records)
