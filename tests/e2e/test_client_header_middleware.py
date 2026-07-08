"""ClientHeaderMiddleware — exige X-Desidia-Client en /api/v1/* (D-05)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_sin_header_devuelve_403() -> None:
    client_sin_header = TestClient(app)

    response = client_sin_header.get("/api/v1/auth/status")

    assert response.status_code == 403
    assert response.json()["error"]["codigo"] == "CLIENTE_NO_AUTORIZADO"


def test_header_incorrecto_devuelve_403() -> None:
    client_header_malo = TestClient(app, headers={"X-Desidia-Client": "otro-cliente"})

    response = client_header_malo.get("/api/v1/auth/status")

    assert response.status_code == 403
    assert response.json()["error"]["codigo"] == "CLIENTE_NO_AUTORIZADO"


def test_header_correcto_pasa(client: TestClient) -> None:
    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200


def test_health_no_requiere_header() -> None:
    """`/health` no tiene prefijo /api/v1/ — sigue siendo el semáforo simple."""
    client_sin_header = TestClient(app)

    response = client_sin_header.get("/health")

    assert response.status_code == 200
