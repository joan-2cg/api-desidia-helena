from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.domain.exceptions import HelenaAuthError
from app.infrastructure.auth.session_cache import get_session_cache
from app.interfaces.http.dependencies import get_helena_login_gateway_factory
from app.main import app


class _FakeHelenaLoginGateway:
    """Doble de prueba: simula obtener_procesos aceptando o rechazando el Basic Auth."""

    def __init__(self, credenciales_validas: bool = True) -> None:
        self._credenciales_validas = credenciales_validas

    async def obtener_procesos(self, _cedula_abogado: str) -> list:
        if not self._credenciales_validas:
            raise HelenaAuthError("credenciales inválidas (fake)")
        return []

    async def close(self) -> None:
        pass


def _usar_fake_login(credenciales_validas: bool = True) -> None:
    app.dependency_overrides[get_helena_login_gateway_factory] = lambda: (
        lambda _usuario, _password: _FakeHelenaLoginGateway(credenciales_validas)
    )


@pytest.fixture(autouse=True)
def _limpiar_session_cache():
    cache = get_session_cache()
    cache.clear()
    _usar_fake_login(credenciales_validas=True)
    yield
    cache.clear()
    app.dependency_overrides.pop(get_helena_login_gateway_factory, None)


def test_status_sin_login_no_esta_autenticado() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/auth/status")

    assert response.status_code == 200
    assert response.json() == {"autenticado": False, "usuario": None}


def test_login_guarda_sesion_y_status_la_refleja() -> None:
    client = TestClient(app)

    login_response = client.post(
        "/api/v1/auth/login", json={"usuario": "jcardenas", "password": "secreta"}
    )
    assert login_response.status_code == 200
    assert login_response.json() == {"status": "ok", "usuario": "jcardenas"}

    status_response = client.get("/api/v1/auth/status")
    assert status_response.json() == {"autenticado": True, "usuario": "jcardenas"}


def test_login_no_expone_password_en_ninguna_respuesta() -> None:
    client = TestClient(app)

    login_response = client.post(
        "/api/v1/auth/login", json={"usuario": "jcardenas", "password": "secreta"}
    )
    status_response = client.get("/api/v1/auth/status")

    assert "secreta" not in login_response.text
    assert "secreta" not in status_response.text


def test_logout_borra_sesion() -> None:
    client = TestClient(app)
    client.post("/api/v1/auth/login", json={"usuario": "jcardenas", "password": "secreta"})

    logout_response = client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 204

    status_response = client.get("/api/v1/auth/status")
    assert status_response.json() == {"autenticado": False, "usuario": None}


def test_login_con_credenciales_invalidas_devuelve_502_y_no_deja_sesion() -> None:
    """Hallazgo 2026-07-07: antes de esta validación, cualquier usuario/
    contraseña quedaba "autenticado" sin verificación real contra Helena."""
    _usar_fake_login(credenciales_validas=False)
    client = TestClient(app)

    login_response = client.post("/api/v1/auth/login", json={"usuario": "malo", "password": "malo"})

    assert login_response.status_code == 502
    assert login_response.json()["error"]["codigo"] == "HELENA_AUTH_ERROR"

    status_response = client.get("/api/v1/auth/status")
    assert status_response.json() == {"autenticado": False, "usuario": None}


def test_sync_sin_login_previo_devuelve_401_sesion_no_iniciada() -> None:
    client = TestClient(app)

    response = client.post("/api/v1/sabana/sync", json={"cedula_abogado": "1031126784"})

    assert response.status_code == 401
    assert response.json()["error"]["codigo"] == "SESION_NO_INICIADA"
