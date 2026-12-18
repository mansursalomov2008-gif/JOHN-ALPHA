import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.main import app
from john_alpha.macro_regime import MacroRegimeRequest, classify_macro_regime

client = TestClient(app)


def snapshot(**overrides):
    data = {
        "as_of_utc": "2026-12-18T09:00:00Z",
        "growth": "accelerating",
        "inflation": "falling",
        "monetary_policy": "neutral",
        "financial_conditions": "easing",
        "risk_sentiment": "risk_on",
        "confidence": "high",
        "sources": ["Analyst assessment"],
    }
    data.update(overrides)
    return MacroRegimeRequest.model_validate(data)


def test_classifies_goldilocks_regime():
    result = classify_macro_regime(snapshot())
    assert result.regime == "GOLDILOCKS"
    assert result.risk_environment == "RISK_ON"
    assert result.sources == ["Analyst assessment"]


def test_classifies_stagflation_risk():
    result = classify_macro_regime(snapshot(growth="slowing", inflation="rising"))
    assert result.regime == "STAGFLATION_RISK"


def test_classifies_growth_slowdown():
    result = classify_macro_regime(snapshot(growth="slowing", inflation="falling"))
    assert result.regime == "GROWTH_SLOWDOWN"


def test_classifies_reflation():
    result = classify_macro_regime(snapshot(growth="accelerating", inflation="rising"))
    assert result.regime == "REFLATION"


def test_mixed_snapshot_does_not_force_direction():
    result = classify_macro_regime(snapshot(growth="stable", inflation="stable"))
    assert result.regime == "MIXED"


def test_conflicting_risk_sentiment_and_conditions_return_mixed():
    result = classify_macro_regime(
        snapshot(risk_sentiment="risk_on", financial_conditions="tightening")
    )
    assert result.risk_environment == "MIXED"
    assert any("конфликтующие сигналы" in item for item in result.caveats)


def test_risk_off_with_easing_conditions_returns_mixed():
    result = classify_macro_regime(
        snapshot(risk_sentiment="risk_off", financial_conditions="easing")
    )
    assert result.risk_environment == "MIXED"


def test_rejects_timestamp_without_timezone():
    with pytest.raises(ValidationError):
        snapshot(as_of_utc="2026-12-18T09:00:00")


def test_rejects_non_utc_timestamp():
    with pytest.raises(ValidationError):
        snapshot(as_of_utc="2026-12-18T14:00:00+05:00")


def test_rejects_unknown_enum_value():
    with pytest.raises(ValidationError):
        snapshot(growth="booming")


def test_rejects_blank_source():
    with pytest.raises(ValidationError):
        snapshot(sources=["  "])


def test_api_returns_transparent_macro_regime():
    response = client.post("/api/macro/regime", json={
        "as_of_utc": "2026-12-18T09:00:00Z",
        "growth": "accelerating",
        "inflation": "falling",
        "monetary_policy": "neutral",
        "financial_conditions": "easing",
        "risk_sentiment": "risk_on",
        "confidence": "medium",
        "sources": ["manual analyst input"],
    })
    assert response.status_code == 200
    assert response.json()["regime"] == "GOLDILOCKS"
    assert "не торговый сигнал" in " ".join(response.json()["caveats"])


def test_api_rejects_extra_fields():
    payload = {
        "as_of_utc": "2026-12-18T09:00:00Z",
        "growth": "accelerating",
        "inflation": "falling",
        "monetary_policy": "neutral",
        "financial_conditions": "easing",
        "risk_sentiment": "risk_on",
        "unexpected": True,
    }
    assert client.post("/api/macro/regime", json=payload).status_code == 422
