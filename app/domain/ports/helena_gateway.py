"""Puerto para acceder a Helena. Ver app/infrastructure/helena/CLAUDE.md.

Implementaciones:
  - FakeHelenaGateway (dev y tests, sin dependencia de Helena real)
  - HelenaHttpGateway (cuando Erik entregue los servicios reales)
"""

from __future__ import annotations

from datetime import date
from typing import Protocol

from app.domain.entities.proceso import Proceso


class HelenaGatewayPort(Protocol):
    """Contrato para consumir los servicios REST de Helena.

    Ambos métodos son async. Levantan excepciones del dominio:
      - HelenaUnavailable en 5xx / red
      - HelenaTimeout en timeout
      - HelenaAuthError en 401/403
    """

    async def obtener_expediente(self, numero_proceso: str) -> Proceso | None:
        """RF-01: expediente por ID de proceso.

        Returns:
            Proceso completo (con documentos y apoderados) o None si no existe.
        """
        ...

    async def obtener_sabana(
        self,
        cedula_abogado: str,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> list[Proceso]:
        """RF-02, RF-03, RF-04, RF-06: sábana por cédula + rango opcional.

        Sin rango: retorna toda la sábana histórica del abogado (RF-03).
        Con rango: filtra por fecha_asignacion (RF-04, RN-07).
        """
        ...
