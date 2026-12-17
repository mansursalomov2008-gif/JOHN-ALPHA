"""FRED-to-PostgreSQL ingestion orchestration."""
from datetime import date, datetime, timezone

from john_alpha.market_data.fred import FredClient
from john_alpha.market_data.storage import MacroObservationRecord, PostgresMacroRepository


def ingest_fred_series(
    series_id: str,
    *,
    start: date | None = None,
    end: date | None = None,
    client: FredClient | None = None,
    repository: PostgresMacroRepository | None = None,
) -> int:
    """Fetch a FRED series and persist its observations with provenance."""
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
