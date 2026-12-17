"""Offline tests for PostgreSQL persistence boundaries."""
from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from john_alpha.market_data.storage import (
    ECBObservationRecord,
    MacroObservationRecord,
    PostgresMacroRepository,
    StorageNotConfigured,
)


def test_database_url_is_required_for_database_operations() -> None:
    repo = PostgresMacroRepository(database_url=None)
    with pytest.raises(StorageNotConfigured):
        repo.initialize()


def test_health_reports_unconfigured_without_database_url() -> None:
    assert PostgresMacroRepository(database_url=None).health()["state"] == "unconfigured"


def test_macro_record_preserves_vintage_and_null_value() -> None:
    record = MacroObservationRecord(
        series_id="DGS10", observation_date=date(2025, 1, 2), value=None,
        realtime_start=date(2025, 1, 3), realtime_end=date(9999, 12, 31),
        source="FRED", retrieved_at=datetime(2025, 1, 4, tzinfo=timezone.utc),
    )
    assert record.value is None
    assert record.realtime_start == date(2025, 1, 3)
    assert record.series_id == "DGS10"


def test_ecb_record_preserves_native_monthly_period_and_dimensions() -> None:
    record = ECBObservationRecord(
        series_key="EXR.M.USD.EUR.SP00.A",
        period="2025-01",
        value=Decimal("1.04"),
        dimensions={"FREQ": "M", "CURRENCY": "USD"},
        retrieved_at=datetime(2025, 2, 1, tzinfo=timezone.utc),
    )
    assert record.period == "2025-01"
    assert record.dimensions["FREQ"] == "M"
    assert record.value == Decimal("1.04")


def test_empty_upserts_do_not_open_database_connection() -> None:
    repo = PostgresMacroRepository(database_url=None)
    assert repo.upsert_many([]) == 0
    assert repo.upsert_ecb_many([]) == 0
