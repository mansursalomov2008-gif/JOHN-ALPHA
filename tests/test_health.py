from fastapi.testclient import TestClient

from john_alpha.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "john-alpha-api"
    assert body["version"] == "0.1.0"
    assert body["timestamp_utc"]


def test_root_endpoint_points_to_api_docs() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["docs"] == "/docs"



def test_jarvis_status_is_explicit_when_model_is_not_connected() -> None:
    response = client.get("/api/jarvis/status")

    assert response.status_code == 200
    body = response.json()
    assert body["assistant"] == "JARVIS"
    assert body["status"] == "not_configured"
    assert body["model_connected"] is False
    assert "не подключена" in body["message"]


def test_jarvis_does_not_fake_an_ai_answer_before_provider_setup() -> None:
    response = client.post(
        "/api/jarvis/chat",
        json={"message": "Проанализируй EUR/USD"},
    )

    assert response.status_code == 503
    assert "Jarvis пока не подключён" in response.json()["detail"]


def test_jarvis_rejects_empty_messages() -> None:
    response = client.post("/api/jarvis/chat", json={"message": "   "})

    assert response.status_code == 422


def test_macro_history_read_endpoint_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.get("/api/macro/history/observations")
    assert response.status_code == 503
    assert "DATABASE_URL не настроен" in response.json()["detail"]


def test_macro_history_ingest_endpoint_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.post(
        "/api/macro/history/observations",
        json={"observations": [{
            "series_id": "US_CPI",
            "observation_period": "2026-11",
            "value": "326.1",
            "unit": "index",
            "source_name": "BLS",
            "source_url": "https://www.bls.gov/",
            "vintage_at": "2026-12-18T13:30:00Z",
            "retrieved_at": "2026-12-18T14:00:00Z"
        }]}
    )
    assert response.status_code == 503
    assert "данные не сохранены" in response.json()["detail"]


def test_fred_vintage_ingest_endpoint_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("FRED_API_KEY", "test-key")
    response = client.post(
        "/api/macro/history/fred/CPI",
        params={"observation_start": "2016-01-01", "observation_end": "2026-12-18"},
    )
    assert response.status_code == 503
    assert "DATABASE_URL не настроен" in response.json()["detail"]


def test_fred_vintage_ingest_endpoint_requires_api_key(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used")
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    response = client.post(
        "/api/macro/history/fred/CPI",
        params={"observation_start": "2016-01-01", "observation_end": "2026-12-18"},
    )
    assert response.status_code == 503
    assert "FRED_API_KEY не настроен" in response.json()["detail"]


def test_point_in_time_dataset_endpoint_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.get(
        "/api/macro/history/dataset",
        params=[
            ("as_of", "2026-11-20T15:00:00Z"),
            ("series_ids", "US_CPI"),
        ],
    )
    assert response.status_code == 503
    assert "DATABASE_URL не настроен" in response.json()["detail"]


def test_point_in_time_dataset_endpoint_rejects_invalid_series(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used")
    response = client.get(
        "/api/macro/history/dataset",
        params=[
            ("as_of", "2026-11-20T15:00:00Z"),
            ("series_ids", "US CPI"),
        ],
    )
    assert response.status_code == 422
    assert "идентификатор" in response.json()["detail"]


def test_macro_history_quality_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.post(
        "/api/macro/history/quality",
        json={
            "series_ids": ["US_CPI"],
            "start_period": "2026-01",
            "end_period": "2026-02",
            "frequency": "monthly",
        },
    )
    assert response.status_code == 503
    assert "DATABASE_URL не настроен" in response.json()["detail"]


def test_macro_history_quality_rejects_invalid_period_format(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used")
    response = client.post(
        "/api/macro/history/quality",
        json={
            "series_ids": ["US_CPI"],
            "start_period": "2026-Q1",
            "end_period": "2026-Q2",
            "frequency": "monthly",
        },
    )
    assert response.status_code == 422
    assert "monthly" in response.json()["detail"]


def test_macro_research_endpoint_requires_database(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    response = client.post(
        "/api/macro/research",
        json={
            "as_of": "2026-12-18T12:00:00Z",
            "us_policy_series": "FEDFUNDS",
            "euro_policy_series": "ECB_DEPOSIT_RATE",
        },
    )
    assert response.status_code == 503
    assert "DATABASE_URL не настроен" in response.json()["detail"]
