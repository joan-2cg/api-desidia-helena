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
