"""Puertos para persistencia. Implementados con SQLAlchemy en infrastructure.

Ver app/infrastructure/persistence/CLAUDE.md.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.entities.abogado import Abogado
from app.domain.entities.proceso import Proceso


class ProcesoRepositoryPort(Protocol):
    async def get_by_numero(self, numero_proceso: str) -> Proceso | None: ...
    async def upsert(self, proceso: Proceso) -> None:
        """RNF-09: idempotente. Ver ADR 0002 UPSERT strategy."""
        ...

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        """Retorna (nuevos, actualizados). Idempotente."""
        ...


class AbogadoRepositoryPort(Protocol):
    async def get_by_cedula(self, cedula: str) -> Abogado | None: ...
    async def upsert(self, abogado: Abogado) -> None: ...
