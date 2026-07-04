"""Use case: sincronizar sábana de procesos por abogado desde Helena.

Cubre RF-02, RF-03, RF-04, RF-06, RF-08. Ver app/application/CLAUDE.md.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from app.domain.exceptions import CedulaInvalida, RangoFechasInvertido
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.domain.ports.repositories import ProcesoRepositoryPort

CEDULA_RE = re.compile(r"^\d{6,12}$")


@dataclass
class ResumenSync:
    procesos_recibidos: int = 0
    procesos_nuevos: int = 0
    procesos_actualizados: int = 0
    warnings: list[str] = field(default_factory=list)


@dataclass
class SyncSabana:
    helena: HelenaGatewayPort
    proceso_repo: ProcesoRepositoryPort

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
            raise RangoFechasInvertido(
                f"fecha_desde ({fecha_desde}) > fecha_hasta ({fecha_hasta})"
            )

        procesos = await self.helena.obtener_sabana(
            cedula_abogado, fecha_desde, fecha_hasta
        )
        nuevos, actualizados = await self.proceso_repo.upsert_many(procesos)

        return ResumenSync(
            procesos_recibidos=len(procesos),
            procesos_nuevos=nuevos,
            procesos_actualizados=actualizados,
        )
