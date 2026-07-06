"""Test e2e del endpoint /api/v1/expediente/{np}."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_expediente_demo_devuelve_datos() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/expediente/NP-DEMO-001")
    assert response.status_code == 200
    body = response.json()
    assert body["numero_proceso"] == "NP-DEMO-001"
    assert body["solicitante"] == "Ana María Pérez López"
    assert len(body["documentos"]) == 1
    assert len(body["apoderados"]) == 1


def test_expediente_inexistente_devuelve_404() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/expediente/NP-NO-EXISTE")
    assert response.status_code == 404
    assert response.json()["error"]["codigo"] == "PROCESO_NO_ENCONTRADO"


def test_expediente_formato_invalido_devuelve_422() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/expediente/!!")
    assert response.status_code == 422
    assert response.json()["error"]["codigo"] == "NUMERO_PROCESO_INVALIDO"
