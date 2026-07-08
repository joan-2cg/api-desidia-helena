"""Tests e2e contra el ambiente TEST REAL de Helena (ADR-0007).

Marcados `@pytest.mark.real` — requieren credenciales en `keyring` y red
hacia `https://www.medellin.gov.co/test`. Se saltan limpio si no hay
credenciales (fixture `helena_credenciales_reales` en `conftest.py`).

Desde ADR-0006, `get_helena_gateway` ya no lee `keyring` directamente — toma
las credenciales del caché de sesión de memoria. El fixture `_login_real`
hace el login vía `POST /api/v1/auth/login` antes de cada test y limpia el
caché después, para no filtrar la sesión real entre tests.

Correr solo estos: `pytest tests/e2e -m real`
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.auth.session_cache import get_session_cache

pytestmark = pytest.mark.real

CEDULA_REAL_CONOCIDA = "1031126784"
NUMERO_PROCESO_REAL_CONOCIDO = "05001333302120150008900"


@pytest.fixture(autouse=True)
def _login_real(client: TestClient, helena_credenciales_reales: tuple[str, str]):
    usuario, password = helena_credenciales_reales
    login = client.post("/api/v1/auth/login", json={"usuario": usuario, "password": password})
    assert login.status_code == 200
    yield
    get_session_cache().clear()


def test_sabana_sync_real_trae_procesos_del_abogado(client: TestClient) -> None:
    response = client.post(
        "/api/v1/sabana/sync",
        json={"cedula_abogado": CEDULA_REAL_CONOCIDA},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["job_id"]
    assert body["procesos_recibidos"] > 0
    assert body["warnings"] == []


def test_expediente_real_devuelve_proceso_ya_sincronizado(client: TestClient) -> None:
    sync = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    assert sync.status_code == 200

    response = client.get(f"/api/v1/expediente/{NUMERO_PROCESO_REAL_CONOCIDO}")
    assert response.status_code == 200
    body = response.json()
    assert body["numero_proceso"] == NUMERO_PROCESO_REAL_CONOCIDO
    assert body["cedula_abogado_activo"] == CEDULA_REAL_CONOCIDA
    assert body["estado"] == "gestión"
    assert body["despacho"] == "juzgado 021 administrativo  de medellín oral"
    assert (
        body["secretaria_generadora"] == "secretaría de gestión humana y servicio a la ciudadanía"
    )
    assert body["cuantia"] == "0.00"

    # Hallazgo 2026-07-07: ExpedienteOut/router solo exponían los campos
    # heredados del schema legado y descartaban en silencio los del contrato
    # real de Helena, aunque ya estuvieran en la BD — RF-01 exige expediente
    # completo. Estos campos deben viajar en la respuesta HTTP, no solo vivir
    # en la entidad de dominio.
    assert body["id_helena"] == 30378
    assert body["radicado23"] == NUMERO_PROCESO_REAL_CONOCIDO
    assert body["rol"] == "demandado"
    assert body["demanda"] == "en contra"
    assert body["jurisdiccion"] == "contenciosa administrativa"
    assert body["tipo_asunto"] == "procesos judiciales"
    assert body["cedula_parte"] == "547597"
    assert body["nombre_abogado"] == "erik neftali ruiz mora"

    # RN clave: este proceso trae documentos reales — si `documentos` sale
    # vacío, la fusión procesos+documentos por `id_helena` en SyncSabana
    # está rota, aunque el resto del expediente se vea bien.
    assert len(body["documentos"]) > 0
    documento = body["documentos"][0]
    assert documento["link"].startswith("http")
    assert documento["nombre_archivo"]


def test_sync_real_es_idempotente(client: TestClient) -> None:
    """RNF-09: repetir el sync no debe duplicar — la segunda corrida solo
    debe actualizar, nunca crear procesos nuevos."""
    primera = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    assert primera.status_code == 200

    segunda = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    assert segunda.status_code == 200
    cuerpo = segunda.json()
    assert cuerpo["procesos_nuevos"] == 0
    assert cuerpo["procesos_actualizados"] == cuerpo["procesos_recibidos"]


def test_sync_status_real_queda_completado(client: TestClient) -> None:
    sync = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    job_id = sync.json()["job_id"]

    status = client.get(f"/api/v1/sync/status/{job_id}")
    assert status.status_code == 200
    assert status.json()["estado"] == "completado"


def test_sync_real_rechaza_cedula_invalida(client: TestClient) -> None:
    response = client.post("/api/v1/sabana/sync", json={"cedula_abogado": "abc"})
    assert response.status_code == 422
