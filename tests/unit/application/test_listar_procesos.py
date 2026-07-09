"""Tests del use case ListarProcesos (RF-05, sábana plana). Ver app/application/CLAUDE.md."""

from __future__ import annotations

from datetime import UTC, datetime

from app.application.use_cases.listar_procesos import ListarProcesos
from app.domain.entities.proceso import Proceso

_PROCESO_A = Proceso(numero_proceso="NP-DEMO-001", estado="gestión", fetched_at=datetime.now(UTC))
_PROCESO_B = Proceso(numero_proceso="NP-DEMO-002", estado="gestión", fetched_at=datetime.now(UTC))


class _FakeRepo:
    def __init__(self, procesos: list[Proceso]) -> None:
        self._procesos = procesos

    async def get_by_numero(self, numero_proceso: str) -> Proceso | None:
        return next((p for p in self._procesos if p.numero_proceso == numero_proceso), None)

    async def upsert(self, proceso: Proceso) -> None:
        self._procesos.append(proceso)

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        self._procesos.extend(procesos)
        return len(procesos), 0

    async def listar_todos(self) -> list[Proceso]:
        return list(self._procesos)


async def test_listar_procesos_retorna_todos_los_de_la_bd() -> None:
    use_case = ListarProcesos(proceso_repo=_FakeRepo([_PROCESO_A, _PROCESO_B]))

    procesos = await use_case.execute()

    assert {p.numero_proceso for p in procesos} == {"NP-DEMO-001", "NP-DEMO-002"}


async def test_listar_procesos_vacio_si_no_hay_nada_sincronizado() -> None:
    use_case = ListarProcesos(proceso_repo=_FakeRepo([]))

    procesos = await use_case.execute()

    assert procesos == []
