"""SqliteProcesoRepository — implementa ProcesoRepositoryPort.

Ver app/infrastructure/persistence/CLAUDE.md §"UPSERT" para el patrón.
RNF-09: idempotencia obligatoria.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.proceso import Proceso
from app.infrastructure.persistence.models import (
    AsignacionModel,
    DocumentoModel,
    ProcesoModel,
)


@dataclass
class SqliteProcesoRepository:
    session: AsyncSession

    async def get_by_numero(self, numero_proceso: str) -> Proceso | None:
        stmt = select(ProcesoModel).where(
            ProcesoModel.numero_proceso == numero_proceso
        )
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return self._to_entity(row)

    async def upsert(self, proceso: Proceso) -> None:
        await self._upsert_proceso(proceso)
        for a in proceso.asignaciones:
            await self._upsert_asignacion(a)
        for d in proceso.documentos:
            await self._upsert_documento(d)
        await self.session.commit()

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        nuevos = 0
        actualizados = 0
        for p in procesos:
            existente = await self.get_by_numero(p.numero_proceso)
            await self._upsert_proceso(p)
            for a in p.asignaciones:
                await self._upsert_asignacion(a)
            for d in p.documentos:
                await self._upsert_documento(d)
            if existente is None:
                nuevos += 1
            else:
                actualizados += 1
        await self.session.commit()
        return nuevos, actualizados

    async def _upsert_proceso(self, p: Proceso) -> None:
        stmt = sqlite_upsert(ProcesoModel).values(
            numero_proceso=p.numero_proceso,
            tipo_proceso=p.tipo_proceso,
            solicitante=p.solicitante,
            despacho=p.despacho,
            estado=p.estado,
            fecha_registro=p.fecha_registro,
            helena_tema=p.helena_tema,
            helena_subtema=p.helena_subtema,
            apoderado_contraparte=p.apoderado_contraparte,
            secretaria_generadora=p.secretaria_generadora,
            cuantia=p.cuantia,
            cedula_abogado_activo=p.cedula_abogado_activo,
            fetched_at=p.fetched_at,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[ProcesoModel.numero_proceso],
            set_={
                "tipo_proceso": stmt.excluded.tipo_proceso,
                "solicitante": stmt.excluded.solicitante,
                "despacho": stmt.excluded.despacho,
                "estado": stmt.excluded.estado,
                "helena_tema": stmt.excluded.helena_tema,
                "helena_subtema": stmt.excluded.helena_subtema,
                "cuantia": stmt.excluded.cuantia,
                "cedula_abogado_activo": stmt.excluded.cedula_abogado_activo,
                "fetched_at": stmt.excluded.fetched_at,
            },
        )
        await self.session.execute(stmt)

    async def _upsert_asignacion(self, a: object) -> None:
        stmt = sqlite_upsert(AsignacionModel).values(
            numero_proceso=a.numero_proceso,  # type: ignore[attr-defined]
            cedula_abogado=a.cedula_abogado,  # type: ignore[attr-defined]
            fecha_asignacion=a.fecha_asignacion,  # type: ignore[attr-defined]
            fecha_fin=a.fecha_fin,  # type: ignore[attr-defined]
            estado=a.estado,  # type: ignore[attr-defined]
        )
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[
                AsignacionModel.numero_proceso,
                AsignacionModel.cedula_abogado,
                AsignacionModel.fecha_asignacion,
            ]
        )
        await self.session.execute(stmt)

    async def _upsert_documento(self, d: object) -> None:
        stmt = sqlite_upsert(DocumentoModel).values(
            numero_proceso=d.numero_proceso,  # type: ignore[attr-defined]
            link=d.link,  # type: ignore[attr-defined]
            tipo=d.tipo,  # type: ignore[attr-defined]
            fecha_notificacion=d.fecha_notificacion,  # type: ignore[attr-defined]
            fecha_creacion=d.fecha_creacion,  # type: ignore[attr-defined]
            nombre_archivo=d.nombre_archivo,  # type: ignore[attr-defined]
        )
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[DocumentoModel.numero_proceso, DocumentoModel.link]
        )
        await self.session.execute(stmt)

    @staticmethod
    def _to_entity(row: ProcesoModel) -> Proceso:
        return Proceso(
            numero_proceso=row.numero_proceso,
            tipo_proceso=row.tipo_proceso,
            solicitante=row.solicitante,
            despacho=row.despacho,
            estado=row.estado,
            fecha_registro=row.fecha_registro,
            helena_tema=row.helena_tema,
            helena_subtema=row.helena_subtema,
            apoderado_contraparte=row.apoderado_contraparte,
            secretaria_generadora=row.secretaria_generadora,
            cuantia=row.cuantia,
            cedula_abogado_activo=row.cedula_abogado_activo,
            fetched_at=row.fetched_at,
        )
