"""Entidad Apoderado. Ver app/domain/CLAUDE.md.

Representa a la parte apoderada del proceso (típicamente contraparte).
NO confundir con Asignacion (asignación abogado interno ↔ proceso).
Ver docs/glossary.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Apoderado:
    identificacion: str
    nombre: str
    fecha_asignacion: datetime
    estado: str  # "Activo" | "Sustituido" | "Retirado"

    def es_activo(self) -> bool:
        return self.estado.strip().upper() == "ACTIVO"
