from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from john_alpha.correlation import CorrelationRequest, calculate_correlation
from john_alpha.main import app

client = TestClient(app)


def test_correlation_matrix_detects_perfect_positive_and_negative_relationships() -> None:
    request = CorrelationRequest.model_validate({
        "returns": {
            "EURUSD": ["1", "2", "3", "4"],
            "DXY": ["-1", "-2", "-3", "-4"],
            "GOLD": ["2", "4", "6", "8"],
        }
    })

    result = calculate_correlation(request)

    assert result.correlation_matrix["DXY"]["EURUSD"] == Decimal("-1")
    assert result.correlation_matrix["EURUSD"]["GOLD"] == Decimal("1")
    assert len(result.high_correlation_pairs) == 3
    assert result.observations == 4


def test_correlation_matrix_is_symmetric_with_unit_diagonal() -> None:
    result = calculate_correlation(CorrelationRequest.model_validate({
        "returns": {
            "A": ["1", "3", "2", "5"],
            "B": ["2", "1", "4", "3"],
        }
    }))

    assert result.correlation_matrix["A"]["B"] == result.correlation_matrix["B"]["A"]
    assert result.correlation_matrix["A"]["A"] == Decimal("1")
    assert result.correlation_matrix["B"]["B"] == Decimal("1")


def test_rejects_return_series_with_different_lengths() -> None:
    with pytest.raises(ValidationError):
        CorrelationRequest.model_validate({
            "returns": {"EURUSD": ["1", "2", "3"], "DXY": ["1", "2", "3", "4"]}
        })


def test_rejects_too_few_observations() -> None:
    with pytest.raises(ValidationError):
        CorrelationRequest.model_validate({
            "returns": {"EURUSD": ["1", "2"], "DXY": ["2", "3"]}
        })


def test_rejects_duplicate_symbols_after_normalization() -> None:
    with pytest.raises(ValidationError):
        CorrelationRequest.model_validate({
            "returns": {"eurusd": ["1", "2", "3"], "EURUSD": ["3", "2", "1"]}
        })


def test_rejects_constant_return_series() -> None:
    request = CorrelationRequest.model_validate({
        "returns": {"EURUSD": ["1", "1", "1"], "DXY": ["2", "3", "4"]}
    })

    with pytest.raises(ValueError, match="constant return series"):
        calculate_correlation(request)


def test_api_returns_correlation_matrix() -> None:
    response = client.post("/api/risk/correlation", json={
        "returns": {
            "EURUSD": ["1", "2", "3"],
            "DXY": ["-1", "-2", "-3"],
        }
    })

    assert response.status_code == 200
    assert Decimal(response.json()["correlation_matrix"]["EURUSD"]["DXY"]) == Decimal("-1")
    assert len(response.json()["high_correlation_pairs"]) == 1
