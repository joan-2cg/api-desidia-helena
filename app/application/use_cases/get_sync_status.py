"""Use case: consultar el estado de un job de sincronización.

Ver app/application/CLAUDE.md. RNF-10 (trazabilidad).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.entities.sync_job import SyncJob
from app.domain.exceptions import SyncJobNoEncontrado
from app.domain.ports.repositories import SyncJobRepositoryPort


@dataclass
class GetSyncStatus:
    sync_job_repo: SyncJobRepositoryPort

    async def execute(self, job_id: str) -> SyncJob:
        job = await self.sync_job_repo.get(job_id)
        if job is None:
            raise SyncJobNoEncontrado(f"job_id '{job_id}' no existe")
        return job
