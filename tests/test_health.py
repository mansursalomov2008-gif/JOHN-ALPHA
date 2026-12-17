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
