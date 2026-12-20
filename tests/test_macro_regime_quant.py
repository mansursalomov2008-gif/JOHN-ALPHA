from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from john_alpha.macro_dataset import PointInTimeMacroDataset
from john_alpha.macro_history import MacroObservation
from john_alpha.macro_regime_quant import (
    MacroIndicatorSpec,
    MacroQuantRegimeRequest,
    classify_quantitative_macro_regime,
)


AS_OF = datetime(2026, 12, 20, tzinfo=UTC)


def obs(series, period, value, source="FRED", vintage=AS_OF):
    return MacroObservation(
        series_id=series,
        observation_period=period,
        value=Decimal(value),
        unit="index",
        source_name=source,
        source_url="https://fred.stlouisfed.org/series/example",
        vintage_at=vintage,
        retrieved_at=AS_OF,
    )


def make_dataset(rows, truncated=False):
    return PointInTimeMacroDataset(
        as_of=AS_OF,
        series_ids=["GROWTH", "INFLATION"],
        observation_count=len(rows),
        observations=rows,
        truncated=truncated,
    )


def spec(series, direction, **overrides):
    data = {
        "series_id": series,
        "unit": "index",
        "frequency": "monthly",
        "max_age_days": 60,
        "direction": direction,
        "min_abs_change": "0.1",
        "lookback_periods": 1,
    }
    data.update(overrides)
    return MacroIndicatorSpec.model_validate(data)


def request(growth_direction="higher_is_stronger", inflation_direction="higher_is_stronger"):
    return MacroQuantRegimeRequest(
        as_of=AS_OF,
        growth_indicators=[spec("GROWTH", growth_direction)],
        inflation_indicators=[spec("INFLATION", inflation_direction)],
    )


def ready_rows(growth=("2026-10", "100", "2026-11", "102"), inflation=("2026-10", "100", "2026-11", "98")):
    return [
        obs("GROWTH", growth[0], growth[1]),
        obs("GROWTH", growth[2], growth[3]),
        obs("INFLATION", inflation[0], inflation[1]),
        obs("INFLATION", inflation[2], inflation[3]),
    ]


def test_quantitative_engine_classifies_goldilocks():
    result = classify_quantitative_macro_regime(make_dataset(ready_rows()), request())
    assert result.status == "ready"
    assert result.regime == "GOLDILOCKS"
    assert result.growth_state == "accelerating"
    assert result.inflation_state == "falling"


def test_quantitative_engine_classifies_reflation():
    rows = ready_rows(inflation=("2026-10", "100", "2026-11", "103"))
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.regime == "REFLATION"


def test_quantitative_engine_classifies_stagflation_risk():
    rows = ready_rows(growth=("2026-10", "100", "2026-11", "98"),
                      inflation=("2026-10", "100", "2026-11", "103"))
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.regime == "STAGFLATION_RISK"


def test_direction_can_be_inverted_for_unemployment_like_series():
    rows = ready_rows(growth=("2026-10", "6", "2026-11", "5"))
    result = classify_quantitative_macro_regime(
        make_dataset(rows),
        request(growth_direction="lower_is_stronger"),
    )
    assert result.growth_state == "accelerating"


def test_quality_gate_blocks_stale_data():
    rows = ready_rows(growth=("2026-01", "100", "2026-02", "102"))
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.status == "insufficient_data"
    assert result.regime == "INSUFFICIENT_DATA"
    assert result.quality.ready is False


def test_truncated_dataset_is_blocked():
    result = classify_quantitative_macro_regime(
        make_dataset(ready_rows(), truncated=True),
        request(),
    )
    assert result.regime == "INSUFFICIENT_DATA"
    assert result.quality.ready is False


def test_future_vintage_is_blocked():
    future = datetime(2026, 12, 21, tzinfo=UTC)
    rows = ready_rows()
    rows[0] = obs("GROWTH", "2026-10", "100", vintage=future)
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.regime == "INSUFFICIENT_DATA"
    assert result.quality.ready is False


def test_historical_source_conflict_is_not_averaged():
    rows = ready_rows()
    rows.append(obs("GROWTH", "2026-10", "101", source="Provider B"))
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.status == "insufficient_data"
    assert result.regime == "INSUFFICIENT_DATA"
    assert result.growth_state is None


def test_insufficient_history_does_not_force_a_regime():
    rows = [
        obs("GROWTH", "2026-11", "102"),
        obs("INFLATION", "2026-10", "100"),
        obs("INFLATION", "2026-11", "98"),
    ]
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.regime == "INSUFFICIENT_DATA"


def test_request_rejects_duplicate_series_across_factors():
    with pytest.raises(ValidationError):
        MacroQuantRegimeRequest(
            as_of=AS_OF,
            growth_indicators=[spec("SAME", "higher_is_stronger")],
            inflation_indicators=[spec("SAME", "higher_is_stronger")],
        )


def test_request_requires_timezone_aware_as_of():
    with pytest.raises(ValidationError):
        MacroQuantRegimeRequest(
            as_of=datetime(2026, 12, 20),
            growth_indicators=[spec("GROWTH", "higher_is_stronger")],
            inflation_indicators=[spec("INFLATION", "higher_is_stronger")],
        )


def test_quantitative_regime_api_returns_quality_gated_classification(monkeypatch):
    from fastapi.testclient import TestClient
    import john_alpha.main as main
    from john_alpha.main import app

    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/test")
    monkeypatch.setattr(
        main,
        "read_point_in_time_macro_dataset",
        lambda *args, **kwargs: make_dataset(ready_rows()),
    )
    payload = {
        "as_of": AS_OF.isoformat(),
        "growth_indicators": [{
            "series_id": "GROWTH",
            "unit": "index",
            "frequency": "monthly",
            "max_age_days": 60,
            "direction": "higher_is_stronger",
            "min_abs_change": "0.1",
            "lookback_periods": 1,
        }],
        "inflation_indicators": [{
            "series_id": "INFLATION",
            "unit": "index",
            "frequency": "monthly",
            "max_age_days": 60,
            "direction": "higher_is_stronger",
            "min_abs_change": "0.1",
            "lookback_periods": 1,
        }],
    }
    response = TestClient(app).post("/api/macro/regime/quantitative", json=payload)
    assert response.status_code == 200
    assert response.json()["regime"] == "GOLDILOCKS"
    assert response.json()["status"] == "ready"
    assert "не генерирует BUY/SELL" in " ".join(response.json()["caveats"])


def test_missing_month_inside_lookback_blocks_classification():
    rows = ready_rows(
        growth=("2026-09", "100", "2026-11", "102"),
        inflation=("2026-10", "100", "2026-11", "98"),
    )
    result = classify_quantitative_macro_regime(make_dataset(rows), request())
    assert result.status == "insufficient_data"
    assert result.regime == "INSUFFICIENT_DATA"
    assert result.growth_state is None


def test_missing_quarter_inside_lookback_blocks_indicator():
    quarterly_spec = spec(
        "GROWTH",
        "higher_is_stronger",
        frequency="quarterly",
        max_age_days=180,
    )
    quarterly_request = MacroQuantRegimeRequest(
        as_of=AS_OF,
        growth_indicators=[quarterly_spec],
        inflation_indicators=[spec("INFLATION", "higher_is_stronger")],
    )
    rows = [
        obs("GROWTH", "2026-Q2", "100"),
        obs("GROWTH", "2026-Q4", "102"),
        obs("INFLATION", "2026-10", "100"),
        obs("INFLATION", "2026-11", "98"),
    ]
    result = classify_quantitative_macro_regime(make_dataset(rows), quarterly_request)
    assert result.status == "insufficient_data"
    assert result.growth_state is None
