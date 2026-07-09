"""Use case: listar todos los procesos ya sincronizados (RF-05, sábana plana).

A diferencia de `SyncSabana`, no llama a Helena — solo lee lo que ya está en
la BD local. Pensado para vistas masivas (ej. listado principal de Desidia)
que necesitan todos los procesos de una vez, no uno por cédula.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.entities.proceso import Proceso
from app.domain.ports.repositories import ProcesoRepositoryPort


@dataclass
class ListarProcesos:
    proceso_repo: ProcesoRepositoryPort

    async def execute(self) -> list[Proceso]:
        return await self.proceso_repo.listar_todos()
