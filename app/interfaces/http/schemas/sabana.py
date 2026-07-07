"""Schemas Pydantic para /sabana/sync.

Ver app/interfaces/CLAUDE.md y CLAUDE.md §9.
"""

from __future__ import annotations

from datetime import date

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
