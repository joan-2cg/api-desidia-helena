from __future__ import annotations

from typing import Protocol

from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso


class HelenaGatewayPort(Protocol):

    async def obtener_procesos(self, cedula_abogado: str) -> list[Proceso]: ...

    async def obtener_documentos(self, cedula_abogado: str) -> dict[int, tuple[Documento, ...]]:
        """Documentos por proceso del abogado, indexados por `id_helena`."""
        ...
