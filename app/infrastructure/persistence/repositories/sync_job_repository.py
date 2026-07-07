from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.sync_job import SyncJob
from app.infrastructure.persistence.models import SyncJobModel


@dataclass
class SqliteSyncJobRepository:
    session: AsyncSession

    async def hay_en_curso(self, cedula_abogado: str) -> bool:
        stmt = select(SyncJobModel.job_id).where(
            SyncJobModel.cedula_abogado == cedula_abogado,
            SyncJobModel.estado == "en_progreso",
        )
        result = await self.session.execute(stmt)
        return result.first() is not None

    async def crear(self, job: SyncJob) -> None:
        self.session.add(
            SyncJobModel(
                job_id=job.job_id,
                cedula_abogado=job.cedula_abogado,
                fecha_desde=job.fecha_desde,
                fecha_hasta=job.fecha_hasta,
                estado=job.estado,
                iniciado_at=job.iniciado_at,
                finalizado_at=job.finalizado_at,
                resumen_json=job.resumen_json,
            )
        )
        await self.session.commit()

    async def marcar_finalizado(self, job_id: str, estado: str, resumen_json: str | None) -> None:
        row = await self.session.get(SyncJobModel, job_id)
        if row is None:
            return
        row.estado = estado
        row.finalizado_at = datetime.now(UTC)
        row.resumen_json = resumen_json
        await self.session.commit()

    async def get(self, job_id: str) -> SyncJob | None:
        row = await self.session.get(SyncJobModel, job_id)
        if row is None:
            return None
        return SyncJob(
            job_id=row.job_id,
            cedula_abogado=row.cedula_abogado,
            estado=row.estado,
            iniciado_at=row.iniciado_at,
            fecha_desde=row.fecha_desde,
            fecha_hasta=row.fecha_hasta,
            finalizado_at=row.finalizado_at,
            resumen_json=row.resumen_json,
        )
