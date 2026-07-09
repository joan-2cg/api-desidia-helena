"""Entidad Documento. Ver app/domain/CLAUDE.md.

Cada archivo o enlace del expediente en Helena. Reemplaza la vieja tabla
Expediente_Helena. La combinación (numero_proceso, link) debe ser única.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Documento:
    numero_proceso: str
    link: str
    tipo: str | None = None
    fecha_notificacion: datetime | None = None
    fecha_creacion: datetime | None = None
    nombre_archivo: str | None = None
