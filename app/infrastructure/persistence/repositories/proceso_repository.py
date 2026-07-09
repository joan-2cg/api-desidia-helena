from __future__ import annotations

from dataclasses import dataclass, replace

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.entities.documento import Documento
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
        stmt = (
            select(ProcesoModel)
            .where(ProcesoModel.numero_proceso == numero_proceso)
            .options(selectinload(ProcesoModel.documentos))
        )
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return self._to_entity(row)

    async def listar_todos(self) -> list[Proceso]:
        """RF-05: sábana plana completa — sin `selectinload` de documentos ni
        asignaciones (evita N+1 en listados de miles de filas). Usar
        `get_by_numero` cuando sí se necesite el expediente completo."""
        stmt = select(ProcesoModel)
        result = await self.session.execute(stmt)
        return [self._to_entity_liviano(row) for row in result.scalars().all()]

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
            existente = await self._existia_antes(p)
            await self._upsert_proceso(p)
            for a in p.asignaciones:
                await self._upsert_asignacion(a)
            for d in p.documentos:
                await self._upsert_documento(d)
            if existente:
                actualizados += 1
            else:
                nuevos += 1
        await self.session.commit()
        return nuevos, actualizados

    async def _existia_antes(self, p: Proceso) -> bool:
        """Considera tanto `numero_proceso` como `id_helena` — si el radicado
        cambió (RN-05, ver `_renombrar_numero_proceso_si_cambio`), el proceso
        ya existía aunque `numero_proceso` todavía no coincida."""
        if p.id_helena is not None:
            stmt = select(ProcesoModel.numero_proceso).where(ProcesoModel.id_helena == p.id_helena)
            if (await self.session.execute(stmt)).scalar_one_or_none() is not None:
                return True
        return await self.get_by_numero(p.numero_proceso) is not None

    async def _renombrar_numero_proceso_si_cambio(self, p: Proceso) -> None:
        """RN-05 / CLAUDE.md §10: `id_helena` es la clave estable de Helena,
        `radicado23` (== `numero_proceso`, nuestra PK) puede cambiar en medio
        del proceso. Sin esto, un cambio de radicado creaba una fila
        duplicada en vez de actualizar la existente (hallazgo 2026-07-07).

        Si ya existe una fila con el mismo `id_helena` bajo un
        `numero_proceso` distinto, renombra esa fila (y sus documentos/
        asignaciones, que la referencian por FK) al nuevo valor — el UPSERT
        normal que sigue después la actualiza como si nunca hubiera cambiado.
        """
        if p.id_helena is None:
            return
        stmt = select(ProcesoModel.numero_proceso).where(ProcesoModel.id_helena == p.id_helena)
        numero_anterior = (await self.session.execute(stmt)).scalar_one_or_none()
        if numero_anterior is None or numero_anterior == p.numero_proceso:
            return

        for modelo in (DocumentoModel, AsignacionModel):
            await self.session.execute(
                update(modelo)
                .where(modelo.numero_proceso == numero_anterior)
                .values(numero_proceso=p.numero_proceso)
            )
        await self.session.execute(
            update(ProcesoModel)
            .where(ProcesoModel.numero_proceso == numero_anterior)
            .values(numero_proceso=p.numero_proceso)
        )

    async def _upsert_proceso(self, p: Proceso) -> None:
        await self._renombrar_numero_proceso_si_cambio(p)
        valores = {
            "numero_proceso": p.numero_proceso,
            "tipo_proceso": p.tipo_proceso,
            "solicitante": p.solicitante,
            "despacho": p.despacho,
            "estado": p.estado,
            "fecha_registro": p.fecha_registro,
            "helena_tema": p.helena_tema,
            "helena_subtema": p.helena_subtema,
            "apoderado_contraparte": p.apoderado_contraparte,
            "secretaria_generadora": p.secretaria_generadora,
            "cuantia": p.cuantia,
            "cedula_abogado_activo": p.cedula_abogado_activo,
            "fetched_at": p.fetched_at,
            "id_helena": p.id_helena,
            "radicado23": p.radicado23,
            "fecha_radicacion": p.fecha_radicacion,
            "fecha_demanda": p.fecha_demanda,
            "id_juzgado": p.id_juzgado,
            "juzgado": p.juzgado,
            "id_tipo_proceso": p.id_tipo_proceso,
            "id_tipo_asunto": p.id_tipo_asunto,
            "tipo_asunto": p.tipo_asunto,
            "id_rol": p.id_rol,
            "rol": p.rol,
            "id_demanda": p.id_demanda,
            "demanda": p.demanda,
            "id_estado": p.id_estado,
            "jurisdiccion": p.jurisdiccion,
            "id_jurisdiccion": p.id_jurisdiccion,
            "tipo_cuantia": p.tipo_cuantia,
            "id_tipo_cuantia": p.id_tipo_cuantia,
            "id_secretaria": p.id_secretaria,
            "id_accion": p.id_accion,
            "cedula_parte": p.cedula_parte,
            "nombre_parte": p.nombre_parte,
            "id_lt": p.id_lt,
            "cedula_abogado_parte": p.cedula_abogado_parte,
            "nombre_abogado_parte": p.nombre_abogado_parte,
            "nombre_abogado": p.nombre_abogado,
            "anio_decision": p.anio_decision,
        }
        stmt = sqlite_upsert(ProcesoModel).values(**valores)
        actualizables = {k: v for k, v in valores.items() if k != "numero_proceso"}
        stmt = stmt.on_conflict_do_update(
            index_elements=[ProcesoModel.numero_proceso],
            set_={k: getattr(stmt.excluded, k) for k in actualizables},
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
    def _to_entity_liviano(row: ProcesoModel) -> Proceso:
        """Sin `documentos` — no toca la relación SQLAlchemy (evita N+1/lazy
        load en contexto async). Usar en listados masivos."""
        return SqliteProcesoRepository._campos_base(row)

    @staticmethod
    def _to_entity(row: ProcesoModel) -> Proceso:
        base = SqliteProcesoRepository._campos_base(row)
        return replace(
            base,
            documentos=tuple(
                Documento(
                    numero_proceso=d.numero_proceso,
                    link=d.link,
                    tipo=d.tipo,
                    fecha_notificacion=d.fecha_notificacion,
                    fecha_creacion=d.fecha_creacion,
                    nombre_archivo=d.nombre_archivo,
                )
                for d in row.documentos
            ),
        )

    @staticmethod
    def _campos_base(row: ProcesoModel) -> Proceso:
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
            id_helena=row.id_helena,
            radicado23=row.radicado23,
            fecha_radicacion=row.fecha_radicacion,
            fecha_demanda=row.fecha_demanda,
            id_juzgado=row.id_juzgado,
            juzgado=row.juzgado,
            id_tipo_proceso=row.id_tipo_proceso,
            id_tipo_asunto=row.id_tipo_asunto,
            tipo_asunto=row.tipo_asunto,
            id_rol=row.id_rol,
            rol=row.rol,
            id_demanda=row.id_demanda,
            demanda=row.demanda,
            id_estado=row.id_estado,
            jurisdiccion=row.jurisdiccion,
            id_jurisdiccion=row.id_jurisdiccion,
            tipo_cuantia=row.tipo_cuantia,
            id_tipo_cuantia=row.id_tipo_cuantia,
            id_secretaria=row.id_secretaria,
            id_accion=row.id_accion,
            cedula_parte=row.cedula_parte,
            nombre_parte=row.nombre_parte,
            id_lt=row.id_lt,
            cedula_abogado_parte=row.cedula_abogado_parte,
            nombre_abogado_parte=row.nombre_abogado_parte,
            nombre_abogado=row.nombre_abogado,
            anio_decision=row.anio_decision,
        )
