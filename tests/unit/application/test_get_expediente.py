"""Tests del use case GetExpediente. Ver app/application/CLAUDE.md."""

from __future__ import annotations

import pytest

from app.application.use_cases.get_expediente import GetExpediente
from app.domain.exceptions import NumeroProcesoInvalido, ProcesoNoEncontrado
from app.infrastructure.helena.fake_gateway import FakeHelenaGateway


class _FakeRepo:
    def __init__(self) -> None:
        self.upserted: list[str] = []

    async def get_by_numero(self, np: str):  # noqa: ARG002
        return None

    async def upsert(self, proceso) -> None:  # type: ignore[no-untyped-def]
        self.upserted.append(proceso.numero_proceso)

    async def upsert_many(self, procesos):  # type: ignore[no-untyped-def]  # noqa: ARG002
        return 0, 0


async def test_get_expediente_retorna_proceso_conocido() -> None:
    use_case = GetExpediente(helena=FakeHelenaGateway(), proceso_repo=_FakeRepo())
    proceso = await use_case.execute("NP-DEMO-001")
    assert proceso.numero_proceso == "NP-DEMO-001"
    assert proceso.solicitante == "Ana María Pérez López"


async def test_get_expediente_valida_formato() -> None:
    use_case = GetExpediente(helena=FakeHelenaGateway(), proceso_repo=_FakeRepo())
    with pytest.raises(NumeroProcesoInvalido):
        await use_case.execute("!!")


async def test_get_expediente_no_encontrado_lanza_excepcion() -> None:
    use_case = GetExpediente(helena=FakeHelenaGateway(), proceso_repo=_FakeRepo())
    with pytest.raises(ProcesoNoEncontrado):
        await use_case.execute("NP-INEXISTENTE-999")


async def test_get_expediente_persiste_en_repo() -> None:
    repo = _FakeRepo()
    use_case = GetExpediente(helena=FakeHelenaGateway(), proceso_repo=repo)
    await use_case.execute("NP-DEMO-001")
    assert repo.upserted == ["NP-DEMO-001"]
