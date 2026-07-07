"""GET /api/v1/sabana — sábana plana completa (RF-05). CLAUDE.md §9."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_listar_sabana_devuelve_200_y_una_lista() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/sabana")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)


def test_listar_sabana_incluye_proceso_ya_sincronizado_con_campos_completos() -> None:
    """Proceso real sincronizado en sesiones anteriores contra Helena test
    (ver docs/diario.md 2026-07-07) — confirma que la fila trae el contrato
    real, no solo los campos heredados del schema legado."""
    client = TestClient(app)

    response = client.get("/api/v1/sabana")

    body = response.json()
    fila = next(
        (p for p in body if p["numero_proceso"] == "05001333302120150008900"),
        None,
    )
    assert fila is not None, "el proceso de referencia no está en la sábana"
    assert fila["cedula_abogado_activo"] == "1031126784"
    assert fila["nombre_abogado"] == "erik neftali ruiz mora"
    assert fila["estado"] == "gestión"
    # id_helena distingue sync real (vocabulario crudo de Helena) de
    # migración legacy (estado normalizado a "Activo") — ver docstring de
    # ProcesoResumenOut. Este proceso vino de un sync real.
    assert fila["id_helena"] == 30378
