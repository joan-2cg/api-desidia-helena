"""Use case: obtener expediente de un proceso desde Helena.

Cubre RF-01. Ver app/application/CLAUDE.md.

Flujo:
  1. Validar formato del número de proceso.
  2. Llamar al gateway (fake o real) para consultar Helena.
  3. Persistir en la BD local con upsert (idempotente).
  4. Retornar la entidad Proceso.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.entities.proceso import Proceso
from app.domain.exceptions import NumeroProcesoInvalido, ProcesoNoEncontrado
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.domain.ports.repositories import ProcesoRepositoryPort

# Radicado colombiano: hasta 23 dígitos + posibles letras/guiones (para NP-DEMO-*).
NUMERO_PROCESO_RE = re.compile(r"^[0-9A-Z\-]{5,30}$")


@dataclass
class GetExpediente:
    helena: HelenaGatewayPort
    proceso_repo: ProcesoRepositoryPort

    async def execute(self, numero_proceso: str) -> Proceso:
        numero_proceso = (numero_proceso or "").strip().upper()
        if not NUMERO_PROCESO_RE.match(numero_proceso):
            raise NumeroProcesoInvalido(
                f"Formato inválido de número de proceso: '{numero_proceso}'"
            )

        proceso = await self.helena.obtener_expediente(numero_proceso)
        if proceso is None:
            raise ProcesoNoEncontrado(
                f"El proceso {numero_proceso} no existe en Helena"
            )

        await self.proceso_repo.upsert(proceso)
        return proceso
