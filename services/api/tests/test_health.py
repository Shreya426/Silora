from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_versioned_health_and_cors() -> None:
    from app.config import Settings
    from app.main import create_app

    client = TestClient(
        create_app(Settings(frontend_origin="https://test.example", api_v1_prefix="/api/v1"))
    )
    response = client.get("/api/v1/health", headers={"Origin": "https://test.example"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "silora-api"}
    assert response.headers["access-control-allow-origin"] == "https://test.example"
    denied = client.get("/health", headers={"Origin": "https://other.example"})
    assert "access-control-allow-origin" not in denied.headers


def test_safe_server_error() -> None:
    from app.config import Settings
    from app.main import create_app

    api = create_app(Settings())

    @api.get("/failure")
    def failure() -> None:
        raise RuntimeError("private detail")

    response = TestClient(api, raise_server_exceptions=False).get("/failure")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
