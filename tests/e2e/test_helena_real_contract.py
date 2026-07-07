"""Tests e2e contra el ambiente TEST REAL de Helena (ADR-0007).

Marcados `@pytest.mark.real` — requieren credenciales en `keyring` y red
hacia `https://www.medellin.gov.co/test`. Se saltan limpio si no hay
credenciales (fixture `helena_credenciales_reales` en `conftest.py`).

Correr solo estos: `pytest tests/e2e -m real`
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.real

CEDULA_REAL_CONOCIDA = "1031126784"
NUMERO_PROCESO_REAL_CONOCIDO = "05001333302120150008900"


def test_sabana_sync_real_trae_procesos_del_abogado(
    helena_credenciales_reales: tuple[str, str],  # noqa: ARG001 — fixture solo dispara el skip
) -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/sabana/sync",
        json={"cedula_abogado": CEDULA_REAL_CONOCIDA},
        headers={"X-Desidia-Client": "pytest-real"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["job_id"]
    assert body["procesos_recibidos"] > 0
    assert body["warnings"] == []


def test_expediente_real_devuelve_proceso_ya_sincronizado(
    helena_credenciales_reales: tuple[str, str],  # noqa: ARG001 — fixture solo dispara el skip
) -> None:
    client = TestClient(app)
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

    # RN clave: este proceso trae documentos reales — si `documentos` sale
    # vacío, la fusión procesos+documentos por `id_helena` en SyncSabana
    # está rota, aunque el resto del expediente se vea bien.
    assert len(body["documentos"]) > 0
    documento = body["documentos"][0]
    assert documento["link"].startswith("http")
    assert documento["nombre_archivo"]


def test_sync_real_es_idempotente(
    helena_credenciales_reales: tuple[str, str],  # noqa: ARG001 — fixture solo dispara el skip
) -> None:
    """RNF-09: repetir el sync no debe duplicar — la segunda corrida solo
    debe actualizar, nunca crear procesos nuevos."""
    client = TestClient(app)
    primera = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    assert primera.status_code == 200

    segunda = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    assert segunda.status_code == 200
    cuerpo = segunda.json()
    assert cuerpo["procesos_nuevos"] == 0
    assert cuerpo["procesos_actualizados"] == cuerpo["procesos_recibidos"]


def test_sync_status_real_queda_completado(
    helena_credenciales_reales: tuple[str, str],  # noqa: ARG001 — fixture solo dispara el skip
) -> None:
    client = TestClient(app)
    sync = client.post("/api/v1/sabana/sync", json={"cedula_abogado": CEDULA_REAL_CONOCIDA})
    job_id = sync.json()["job_id"]

    status = client.get(f"/api/v1/sync/status/{job_id}")
    assert status.status_code == 200
    assert status.json()["estado"] == "completado"


def test_sync_real_rechaza_cedula_invalida(
    helena_credenciales_reales: tuple[str, str],  # noqa: ARG001 — fixture solo dispara el skip
) -> None:
    client = TestClient(app)
    response = client.post("/api/v1/sabana/sync", json={"cedula_abogado": "abc"})
    assert response.status_code == 422
