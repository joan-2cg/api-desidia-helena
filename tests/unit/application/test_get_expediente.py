"""Tests del use case GetExpediente. Ver app/application/CLAUDE.md."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.use_cases.get_expediente import GetExpediente
from app.domain.entities.proceso import Proceso
from app.domain.exceptions import NumeroProcesoInvalido, ProcesoNoEncontrado

_PROCESO_DEMO = Proceso(
    numero_proceso="NP-DEMO-001",
    solicitante="Ana María Pérez López",
    estado="gestión",
    fetched_at=datetime.now(UTC),
)


class _FakeRepo:
    def __init__(self, procesos: dict[str, Proceso] | None = None) -> None:
        self._procesos = procesos or {}

    async def get_by_numero(self, numero_proceso: str) -> Proceso | None:
        return self._procesos.get(numero_proceso)

    async def upsert(self, proceso: Proceso) -> None:
        self._procesos[proceso.numero_proceso] = proceso

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        for p in procesos:
            self._procesos[p.numero_proceso] = p
        return len(procesos), 0


async def test_get_expediente_retorna_proceso_conocido() -> None:
    repo = _FakeRepo({"NP-DEMO-001": _PROCESO_DEMO})
    use_case = GetExpediente(proceso_repo=repo)
    proceso = await use_case.execute("NP-DEMO-001")
    assert proceso.numero_proceso == "NP-DEMO-001"
    assert proceso.solicitante == "Ana María Pérez López"


async def test_get_expediente_valida_formato() -> None:
    use_case = GetExpediente(proceso_repo=_FakeRepo())
    with pytest.raises(NumeroProcesoInvalido):
        await use_case.execute("!!")


async def test_get_expediente_no_encontrado_lanza_excepcion() -> None:
    use_case = GetExpediente(proceso_repo=_FakeRepo())
    with pytest.raises(ProcesoNoEncontrado):
        await use_case.execute("NP-INEXISTENTE-999")
