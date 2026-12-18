from datetime import UTC, datetime
from decimal import Decimal

from john_alpha.macro_dataset import PointInTimeMacroDataset
from john_alpha.macro_dataset_quality import (
    MacroDatasetQualityRequest,
    assess_macro_dataset_quality,
)


def observation(series="FEDFUNDS", period="2026-11", value="4.0", unit="percent", source="FRED"):
    return {
        "series_id": series,
        "observation_period": period,
        "value": Decimal(value),
        "unit": unit,
        "source_name": source,
        "source_url": "https://fred.stlouisfed.org/series/FEDFUNDS",
        "vintage_at": datetime(2026, 12, 1, tzinfo=UTC),
        "retrieved_at": datetime(2026, 12, 2, tzinfo=UTC),
    }


def dataset(*observations):
    return PointInTimeMacroDataset(
        as_of=datetime(2026, 12, 18, tzinfo=UTC),
        series_ids=["FEDFUNDS"],
        observation_count=len(observations),
        observations=list(observations),
    )


def requirement(**overrides):
    values = {
        "series_id": "FEDFUNDS",
        "unit": "percent",
        "frequency": "monthly",
        "max_age_days": 60,
    }
    values.update(overrides)
    return MacroDatasetQualityRequest(requirements=[values])


def test_quality_gate_accepts_matching_fresh_series():
    report = assess_macro_dataset_quality(
        dataset(observation()), requirement()
    )
    assert report.ready is True
    assert report.series[0].status == "ready"
    assert report.series[0].age_days == 18


def test_quality_gate_fails_closed_for_missing_series():
    report = assess_macro_dataset_quality(
        dataset(), requirement()
    )
    assert report.ready is False
    assert report.series[0].status == "missing"


def test_quality_gate_detects_unit_mismatch():
    report = assess_macro_dataset_quality(
        dataset(observation(unit="index")),
        requirement(),
    )
    assert report.ready is False
    assert report.series[0].status == "unit_mismatch"


def test_quality_gate_detects_frequency_mismatch():
    report = assess_macro_dataset_quality(
        dataset(observation(period="2026-Q3")),
        requirement(),
    )
    assert report.ready is False
    assert report.series[0].status == "frequency_mismatch"


def test_quality_gate_detects_stale_series():
    report = assess_macro_dataset_quality(
        dataset(observation(period="2026-01")),
        requirement(max_age_days=30),
    )
    assert report.ready is False
    assert report.series[0].status == "stale"


def test_quality_gate_detects_conflicting_sources():
    report = assess_macro_dataset_quality(
        dataset(
            observation(value="4.0", source="FRED"),
            observation(value="4.25", source="Provider B"),
        ),
        requirement(),
    )
    assert report.ready is False
    assert report.series[0].status == "source_conflict"


def test_quality_gate_accepts_matching_multi_source_values():
    report = assess_macro_dataset_quality(
        dataset(
            observation(value="4.0", source="FRED"),
            observation(value="4.0", source="Provider B"),
        ),
        requirement(),
    )
    assert report.ready is True
    assert report.series[0].sources == ["FRED", "Provider B"]
