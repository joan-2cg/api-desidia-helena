"""Use case: sincronizar sábana de procesos por abogado desde Helena.

Cubre RF-02, RF-03, RF-06, RF-08. Ver app/application/CLAUDE.md.

RF-04 (filtro por rango de `fecha_asignacion`) está en pausa: el contrato
real de Helena (confirmado 6 jul 2026) no expone ningún campo de fecha de
asignación del abogado al proceso — ver P-09 en `CLAUDE.md` raíz §14.
Mientras no se resuelva con Erik/Miguel, si se piden `fecha_desde`/
`fecha_hasta` el use case lo advierte en `ResumenSync.warnings` y NO filtra
(mejor ser explícito que fingir un filtro incorrecto).

RNF-09 + RNF-10: cada ejecución queda registrada en `sync_jobs`. Si ya hay
un job `en_progreso` para la misma cédula, se rechaza con `SyncYaEnCurso`
(409) en vez de lanzar una sincronización concurrente duplicada.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime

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
        if fecha_desde or fecha_hasta:
            warnings.append(
                "RF-04 no soportado por el contrato real de Helena: no expone "
                "fecha_asignacion. Se ignoró el rango y se trajeron todos los "
                "procesos activos del abogado. Ver P-09."
            )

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
