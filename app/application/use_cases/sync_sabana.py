from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime

from app.domain.entities.proceso import Proceso
from app.domain.entities.sync_job import SyncJob
from app.domain.exceptions import CedulaInvalida, RangoFechasInvertido, SyncYaEnCurso
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.domain.ports.repositories import ProcesoRepositoryPort, SyncJobRepositoryPort

CEDULA_RE = re.compile(r"^\d{6,12}$")


@dataclass
class ResumenSync:
    job_id: str = ""
    procesos_recibidos: int = 0
    procesos_nuevos: int = 0
    procesos_actualizados: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class SyncSabana:
    helena: HelenaGatewayPort
    proceso_repo: ProcesoRepositoryPort
    sync_job_repo: SyncJobRepositoryPort

    async def execute(
        self,
        cedula_abogado: str,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> ResumenSync:
        cedula_abogado = (cedula_abogado or "").strip()
        if not CEDULA_RE.match(cedula_abogado):
            raise CedulaInvalida(f"Cédula inválida: '{cedula_abogado}'")

        if fecha_desde and fecha_hasta and fecha_desde > fecha_hasta:
            raise RangoFechasInvertido(f"fecha_desde ({fecha_desde}) > fecha_hasta ({fecha_hasta})")

        if await self.sync_job_repo.hay_en_curso(cedula_abogado):
            raise SyncYaEnCurso(f"Ya hay una sincronización en curso para '{cedula_abogado}'")

        warnings: list[str] = []

        job_id = uuid.uuid4().hex[:12]
        ahora = datetime.now(UTC)
        await self.sync_job_repo.crear(
            SyncJob(
                job_id=job_id,
                cedula_abogado=cedula_abogado,
                estado="en_progreso",
                iniciado_at=ahora,
                fecha_desde=_a_datetime(fecha_desde),
                fecha_hasta=_a_datetime(fecha_hasta),
            )
        )

        try:
            procesos = await self.helena.obtener_procesos(cedula_abogado)
            documentos_por_proceso = await self.helena.obtener_documentos(cedula_abogado)
            procesos = [
                replace(
                    p,
                    documentos=(
                        documentos_por_proceso.get(p.id_helena, p.documentos)
                        if p.id_helena is not None
                        else p.documentos
                    ),
                    fetched_at=ahora,
                )
                for p in procesos
            ]

            if fecha_desde or fecha_hasta:
                procesos, excluidos_sin_fecha = _filtrar_por_fecha_asignacion(
                    procesos, fecha_desde, fecha_hasta
                )
                if excluidos_sin_fecha:
                    warnings.append(
                        f"RF-04: {excluidos_sin_fecha} proceso(s) sin fecha_asignacion "
                        "se excluyeron del rango solicitado (dato no disponible)."
                    )

            nuevos, actualizados = await self.proceso_repo.upsert_many(procesos)
        except Exception:
            await self.sync_job_repo.marcar_finalizado(job_id, estado="error", resumen_json=None)
            raise

        resumen = ResumenSync(
            job_id=job_id,
            procesos_recibidos=len(procesos),
            procesos_nuevos=nuevos,
            procesos_actualizados=actualizados,
            warnings=warnings,
        )
        await self.sync_job_repo.marcar_finalizado(
            job_id, estado="completado", resumen_json=json.dumps(resumen.__dict__)
        )
        return resumen


def _a_datetime(valor: date | None) -> datetime | None:
    if valor is None:
        return None
    return datetime(valor.year, valor.month, valor.day, tzinfo=UTC)


def _filtrar_por_fecha_asignacion(
    procesos: list[Proceso], fecha_desde: date | None, fecha_hasta: date | None
) -> tuple[list[Proceso], int]:
    """RF-04/RN-07: filtra por la fecha de la asignación activa (P-09
    resuelta 8 jul 2026 — Helena ahora expone `fechaAsignacion`).

    Retorna (procesos_en_rango, cantidad_excluida_por_falta_de_dato). Un
    proceso sin asignación activa (dato faltante) se excluye del rango en
    vez de incluirlo a ciegas — más seguro que fingir certeza."""
    en_rango: list[Proceso] = []
    excluidos_sin_fecha = 0
    for p in procesos:
        asignacion = p.asignacion_activa()
        if asignacion is None:
            excluidos_sin_fecha += 1
            continue
        fecha = asignacion.fecha_asignacion.date()
        if fecha_desde and fecha < fecha_desde:
            continue
        if fecha_hasta and fecha > fecha_hasta:
            continue
        en_rango.append(p)
    return en_rango, excluidos_sin_fecha
