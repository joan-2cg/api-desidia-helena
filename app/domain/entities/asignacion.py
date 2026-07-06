"""Entidad Asignación. Ver app/domain/CLAUDE.md.

Reemplaza la vieja tabla Apoderados (mal concebida en el schema legado —
ver ADR 0001 y docs/reference/Diccionario_Datos_Control_Desidia.xlsx hoja
'Calidad_Datos').

Invariantes:
  - RN-05: un proceso puede cambiar de abogado en el tiempo (histórico).
  - Una asignación es activa ⟺ estado == 'Activo' Y fecha_fin is None.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Asignacion:
    numero_proceso: str
    cedula_abogado: str
    fecha_asignacion: datetime
    estado: str  # "Activo" | "Sustituido" | "Retirado"
    fecha_fin: datetime | None = None

    def es_activa(self) -> bool:
        """RN-05: activa ⟺ estado Activo y sin fecha_fin."""
        return self.estado.strip().upper() == "ACTIVO" and self.fecha_fin is None
