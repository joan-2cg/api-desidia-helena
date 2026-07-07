"""Schemas Pydantic para /sabana/sync y /sabana (listado plano).

Ver app/interfaces/CLAUDE.md y CLAUDE.md §9.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class SyncSabanaIn(BaseModel):
    cedula_abogado: str = Field(..., pattern=r"^\d{6,12}$")
    fecha_desde: date | None = None
    fecha_hasta: date | None = None


class SyncSabanaOut(BaseModel):
    job_id: str
    cedula_abogado: str
    procesos_recibidos: int
    procesos_nuevos: int
    procesos_actualizados: int
    warnings: list[str] = Field(default_factory=list)


class ProcesoResumenOut(BaseModel):
    """Una fila de la sábana plana completa (RF-05) — sin documentos ni
    apoderados embebidos, pensada para listados masivos.

    `id_helena` distingue el origen del dato: si no es `None`, el proceso
    pasó por un sync real contra Helena y `estado` trae el vocabulario crudo
    de Helena (`gestión`, `cerrado`, `cobro`...). Si es `None`, el proceso
    solo existe por la migración legacy del Día 2, cuyo script normalizó el
    estado a una etiqueta propia (`Activo`) que NO coincide con el
    vocabulario real de Helena — un consumidor que filtre por texto de
    `estado` debe tratar estos casos distinto (ver hallazgo 2026-07-07).
    """

    numero_proceso: str
    tipo_proceso: str | None = None
    despacho: str | None = None
    estado: str | None = None
    cedula_abogado_activo: str | None = None
    nombre_abogado: str | None = None
    fecha_radicacion: datetime | None = None
    cuantia: Decimal | None = None
    id_helena: int | None = None
