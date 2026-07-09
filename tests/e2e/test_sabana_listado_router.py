"""GET /api/v1/sabana — sábana plana completa (RF-05). CLAUDE.md §9."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.models import AbogadoModel, ProcesoModel


def test_listar_sabana_devuelve_200_y_una_lista(client: TestClient) -> None:
    response = client.get("/api/v1/sabana")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)


async def test_listar_sabana_incluye_proceso_ya_sincronizado_con_campos_completos(
    client: TestClient, in_memory_session: AsyncSession
) -> None:
    """Siembra un proceso sintético con `id_helena` (sync real) directo en la
    misma sesión que ve la API bajo prueba (`client` sobreescribe
    `get_session` hacia `in_memory_session`, ver conftest.py) — confirma que
    la sábana expone el contrato real de Helena y no solo los campos
    heredados del schema legado, sin depender de datos reales externos
    (tests/CLAUDE.md: nunca BD real, siempre fixture aislada)."""
    in_memory_session.add(
        AbogadoModel(cedula="900000001", nombres="abogado de prueba", activo=True)
    )
    in_memory_session.add(
        ProcesoModel(
            numero_proceso="00000000000000000000001",
            estado="gestión",
            cedula_abogado_activo="900000001",
            nombre_abogado="abogado de prueba",
            fetched_at=datetime.now(UTC),
            id_helena=999999,
        )
    )
    await in_memory_session.commit()

    response = client.get("/api/v1/sabana")

    body = response.json()
    fila = next(
        (p for p in body if p["numero_proceso"] == "00000000000000000000001"),
        None,
    )
    assert fila is not None, "el proceso de referencia no está en la sábana"
    assert fila["cedula_abogado_activo"] == "900000001"
    assert fila["nombre_abogado"] == "abogado de prueba"
    assert fila["estado"] == "gestión"
    # id_helena distingue sync real (vocabulario crudo de Helena) de
    # migración legacy (estado normalizado a "Activo") — ver docstring de
    # ProcesoResumenOut. Este proceso simula uno que vino de un sync real.
    assert fila["id_helena"] == 999999
