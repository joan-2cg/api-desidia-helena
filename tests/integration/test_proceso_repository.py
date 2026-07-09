"""Tests de integración de SqliteProcesoRepository contra SQLite in-memory.

Ver tests/CLAUDE.md y app/infrastructure/persistence/CLAUDE.md.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso
from app.infrastructure.persistence.repositories.proceso_repository import (
    SqliteProcesoRepository,
)


async def test_listar_todos_retorna_todos_los_procesos_persistidos(
    in_memory_session: AsyncSession,
) -> None:
    repo = SqliteProcesoRepository(session=in_memory_session)
    ahora = datetime.now(UTC)
    await repo.upsert_many(
        [
            Proceso(numero_proceso="NP-A", estado="gestión", fetched_at=ahora),
            Proceso(numero_proceso="NP-B", estado="gestión", fetched_at=ahora),
        ]
    )

    procesos = await repo.listar_todos()

    assert {p.numero_proceso for p in procesos} == {"NP-A", "NP-B"}


async def test_listar_todos_no_incluye_documentos_pero_get_by_numero_si(
    in_memory_session: AsyncSession,
) -> None:
    """RF-01 necesita documentos (get_by_numero); RF-05 (listar_todos) es
    deliberadamente liviano — no debe cargar la relación documentos."""
    repo = SqliteProcesoRepository(session=in_memory_session)
    ahora = datetime.now(UTC)
    proceso = Proceso(
        numero_proceso="NP-CON-DOCS",
        estado="gestión",
        fetched_at=ahora,
        documentos=(Documento(numero_proceso="NP-CON-DOCS", link="https://ejemplo.test/doc.pdf"),),
    )
    await repo.upsert(proceso)

    listado = await repo.listar_todos()
    completo = await repo.get_by_numero("NP-CON-DOCS")

    (fila,) = [p for p in listado if p.numero_proceso == "NP-CON-DOCS"]
    assert fila.documentos == ()
    assert completo is not None
    assert len(completo.documentos) == 1


async def test_listar_todos_vacio_si_no_hay_procesos(in_memory_session: AsyncSession) -> None:
    repo = SqliteProcesoRepository(session=in_memory_session)

    assert await repo.listar_todos() == []


async def test_cambio_de_radicado_renombra_en_vez_de_duplicar(
    in_memory_session: AsyncSession,
) -> None:
    """RN-05 / hallazgo 2026-07-07: `id_helena` es la clave estable; el
    `radicado23` (numero_proceso, nuestra PK) puede cambiar. Sin el fix,
    esto creaba una fila duplicada en vez de actualizar la existente."""
    repo = SqliteProcesoRepository(session=in_memory_session)
    ahora = datetime.now(UTC)
    original = Proceso(
        numero_proceso="RADICADO-VIEJO",
        id_helena=999,
        estado="gestión",
        fetched_at=ahora,
        documentos=(Documento(numero_proceso="RADICADO-VIEJO", link="https://ejemplo.test/a.pdf"),),
    )
    await repo.upsert(original)

    renombrado = Proceso(
        numero_proceso="RADICADO-NUEVO",
        id_helena=999,
        estado="cerrado",
        fetched_at=ahora,
    )
    await repo.upsert(renombrado)

    todos = await repo.listar_todos()
    assert [p.numero_proceso for p in todos] == ["RADICADO-NUEVO"], "no debe quedar duplicado"

    completo = await repo.get_by_numero("RADICADO-NUEVO")
    assert completo is not None
    assert completo.estado == "cerrado"
    assert len(completo.documentos) == 1, "el documento debe seguir al proceso renombrado"

    assert await repo.get_by_numero("RADICADO-VIEJO") is None


async def test_upsert_many_cuenta_cambio_de_radicado_como_actualizado(
    in_memory_session: AsyncSession,
) -> None:
    repo = SqliteProcesoRepository(session=in_memory_session)
    ahora = datetime.now(UTC)
    await repo.upsert_many(
        [Proceso(numero_proceso="RAD-1", id_helena=111, estado="gestión", fetched_at=ahora)]
    )

    nuevos, actualizados = await repo.upsert_many(
        [Proceso(numero_proceso="RAD-2", id_helena=111, estado="gestión", fetched_at=ahora)]
    )

    assert (nuevos, actualizados) == (0, 1)


async def test_anio_decision_persiste_y_se_recupera(in_memory_session: AsyncSession) -> None:
    """P-10 resuelta 7 jul: anioDecision es relevante para el dominio."""
    repo = SqliteProcesoRepository(session=in_memory_session)
    ahora = datetime.now(UTC)
    await repo.upsert(
        Proceso(numero_proceso="NP-ANIO", estado="gestión", fetched_at=ahora, anio_decision=4)
    )

    completo = await repo.get_by_numero("NP-ANIO")

    assert completo is not None
    assert completo.anio_decision == 4
