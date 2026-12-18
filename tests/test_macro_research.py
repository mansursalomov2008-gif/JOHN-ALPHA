from datetime import UTC, datetime
from decimal import Decimal

import pytest

from john_alpha.macro_history import MacroObservation
from john_alpha.macro_research import build_macro_research_report


def obs(series, period, value, unit="percent", source="official"):
    return MacroObservation(
        series_id=series,
        observation_period=period,
        value=Decimal(value),
        unit=unit,
        source_name=source,
        source_url="https://example.com/data",
        vintage_at=datetime(2026, 12, 1, tzinfo=UTC),
        retrieved_at=datetime(2026, 12, 2, tzinfo=UTC),
    )


def test_macro_research_calculates_us_minus_euro_policy_spread():
    report = build_macro_research_report(
        as_of=datetime(2026, 12, 18, tzinfo=UTC),
        observations=[
            obs("US_POLICY", "2026-11", "4.00"),
            obs("EA_POLICY", "2026-12-11", "2.00"),
            obs("US_CPI_YOY", "2026-10", "3.1"),
            obs("EA_HICP_YOY", "2026-11", "2.2"),
        ],
        us_policy_series="US_POLICY",
        euro_policy_series="EA_POLICY",
        us_inflation_series="US_CPI_YOY",
        euro_inflation_series="EA_HICP_YOY",
    )
    assert report.policy_rate_differential.us_minus_euro == Decimal("2.00")
    assert report.policy_rate_differential.periods_match is False
    assert report.inflation_differential is not None
    assert report.inflation_differential.us_minus_euro == Decimal("0.9")
    assert report.regime_context == "US_POLICY_RATE_ABOVE_EURO_AREA"
    assert report.trading_signal == "NONE"


def test_macro_research_rejects_mismatched_units_and_marks_partial():
    report = build_macro_research_report(
        as_of=datetime(2026, 12, 18, tzinfo=UTC),
        observations=[
            obs("US_POLICY", "2026-11", "4.0", "percent"),
            obs("EA_POLICY", "2026-12", "2.0", "basis_points"),
        ],
        us_policy_series="US_POLICY",
        euro_policy_series="EA_POLICY",
    )
    assert report.policy_rate_differential.status == "unit_mismatch"
    assert report.regime_context == "INSUFFICIENT_DATA"


def test_macro_research_requires_both_inflation_series():
    with pytest.raises(ValueError, match="обе серии"):
        build_macro_research_report(
            as_of=datetime(2026, 12, 18, tzinfo=UTC),
            observations=[],
            us_policy_series="US_POLICY",
            euro_policy_series="EA_POLICY",
            us_inflation_series="US_CPI_YOY",
        )


def test_macro_research_selects_latest_period_and_latest_vintage():
    older = obs("US_POLICY", "2026-10", "3.8")
    newer = obs("US_POLICY", "2026-11", "4.0")
    report = build_macro_research_report(
        as_of=datetime(2026, 12, 18, tzinfo=UTC),
        observations=[older, newer, obs("EA_POLICY", "2026-11", "2.0")],
        us_policy_series="US_POLICY",
        euro_policy_series="EA_POLICY",
    )
    assert report.policy_rate_differential.us_period == "2026-11"
    assert report.policy_rate_differential.us_value == Decimal("4.0")
    assert report.policy_rate_differential.periods_match is True


def test_macro_research_fails_closed_on_competing_sources_for_latest_period():
    report = build_macro_research_report(
        as_of=datetime(2026, 12, 18, tzinfo=UTC),
        observations=[
            obs("US_POLICY", "2026-11", "4.0", source="FRED"),
            obs("US_POLICY", "2026-11", "3.9", source="ALT_PROVIDER"),
            obs("EA_POLICY", "2026-11", "2.0", source="ECB"),
        ],
        us_policy_series="US_POLICY",
        euro_policy_series="EA_POLICY",
    )
    assert report.policy_rate_differential.status == "source_conflict"
    assert report.policy_rate_differential.us_minus_euro is None
    assert report.regime_context == "INSUFFICIENT_DATA"

def test_macro_research_rejects_future_vintages_in_snapshot():
    future = MacroObservation(
        series_id="US_POLICY",
        observation_period="2026-11",
        value=Decimal("4.0"),
        unit="percent",
        source_name="official",
        source_url="https://example.com/data",
        vintage_at=datetime(2026, 12, 19, tzinfo=UTC),
        retrieved_at=datetime(2026, 12, 19, tzinfo=UTC),
    )
    with pytest.raises(ValueError, match="позже as_of"):
        build_macro_research_report(
            as_of=datetime(2026, 12, 18, tzinfo=UTC),
            observations=[future, obs("EA_POLICY", "2026-11", "2.0")],
            us_policy_series="US_POLICY",
            euro_policy_series="EA_POLICY",
        )
