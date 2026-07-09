"""Puertos para persistencia. Implementados con SQLAlchemy en infrastructure.

Ver app/infrastructure/persistence/CLAUDE.md.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.entities.abogado import Abogado
from app.domain.entities.proceso import Proceso
from app.domain.entities.sync_job import SyncJob


class ProcesoRepositoryPort(Protocol):
    async def get_by_numero(self, numero_proceso: str) -> Proceso | None: ...
    async def upsert(self, proceso: Proceso) -> None:
        """RNF-09: idempotente. Ver ADR 0002 UPSERT strategy."""
        ...

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        """Retorna (nuevos, actualizados). Idempotente."""
        ...

    async def listar_todos(self) -> list[Proceso]:
        """RF-05: sábana plana completa, sin filtro por cédula ni documentos
        embebidos — para listados masivos (ej. tabla principal de Desidia)."""
        ...


class AbogadoRepositoryPort(Protocol):
    async def get_by_cedula(self, cedula: str) -> Abogado | None: ...
    async def upsert(self, abogado: Abogado) -> None: ...


class SyncJobRepositoryPort(Protocol):
    """Trazabilidad de sync (RNF-09, RNF-10). Ver app/domain/entities/sync_job.py."""

    async def hay_en_curso(self, cedula_abogado: str) -> bool:
        """RNF-09: True si ya existe un job 'en_progreso' para esa cédula."""
        ...

    async def crear(self, job: SyncJob) -> None: ...

    async def marcar_finalizado(
        self, job_id: str, estado: str, resumen_json: str | None
    ) -> None: ...

    async def get(self, job_id: str) -> SyncJob | None: ...
