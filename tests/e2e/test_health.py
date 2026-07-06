"""Test e2e del endpoint /health."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health_devuelve_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["gateway_mode"] == "fake"
