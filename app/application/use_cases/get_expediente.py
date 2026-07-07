"""Use case: obtener expediente de un proceso ya sincronizado localmente.

Cubre RF-01. Ver app/application/CLAUDE.md.

Hallazgo de arquitectura (6 jul 2026): Helena NO expone consulta por
`id_proceso` — solo por `docabogado` (cédula, ver `SyncSabana`). Por lo
tanto este endpoint SIEMPRE lee de la BD local ya sincronizada; nunca hace
proxy directo a Helena. Si el proceso no se ha sincronizado todavía (ningún
`SyncSabana` lo trajo), no existe para Desidia.

Flujo:
  1. Validar formato del número de proceso.
  2. Leer de la BD local (`ProcesoRepositoryPort`).
  3. Retornar la entidad Proceso, o levantar `ProcesoNoEncontrado`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.entities.proceso import Proceso
from app.domain.exceptions import NumeroProcesoInvalido, ProcesoNoEncontrado
from app.domain.ports.repositories import ProcesoRepositoryPort

# Radicado colombiano: hasta 23 dígitos + posibles letras/guiones (para NP-DEMO-*).
NUMERO_PROCESO_RE = re.compile(r"^[0-9A-Z\-]{5,30}$")


@dataclass
class GetExpediente:
    proceso_repo: ProcesoRepositoryPort

    async def execute(self, numero_proceso: str) -> Proceso:
        numero_proceso = (numero_proceso or "").strip().upper()
        if not NUMERO_PROCESO_RE.match(numero_proceso):
            raise NumeroProcesoInvalido(
                f"Formato inválido de número de proceso: '{numero_proceso}'"
            )

        proceso = await self.proceso_repo.get_by_numero(numero_proceso)
        if proceso is None:
            raise ProcesoNoEncontrado(
                f"El proceso {numero_proceso} no está sincronizado localmente"
            )

        return proceso
