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
