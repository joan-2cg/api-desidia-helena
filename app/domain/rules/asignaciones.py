"""Reglas de negocio para asignaciones abogado ↔ proceso.

Reglas cubiertas (ver CLAUDE.md §6):
  - RN-05: un proceso puede cambiar de abogado en el tiempo.
  - RN-07: la fecha de asignación es el cursor de sync incremental.
"""

from __future__ import annotations

from datetime import datetime

from app.domain.entities.asignacion import Asignacion


def encontrar_asignacion_activa(asignaciones: list[Asignacion]) -> Asignacion | None:
    """Retorna la asignación activa (estado Activo y sin fecha_fin).

    Si hay múltiples activas (inconsistencia), retorna la más reciente.
    """
    activas = [a for a in asignaciones if a.es_activa()]
    if not activas:
        return None
    return max(activas, key=lambda a: a.fecha_asignacion)


def es_asignacion_reciente(asignacion: Asignacion, umbral: datetime) -> bool:
    """RN-07: para sync incremental, comparar contra fecha_asignacion."""
    return asignacion.fecha_asignacion >= umbral
