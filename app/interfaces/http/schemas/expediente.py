"""Schemas Pydantic para el endpoint /expediente.

Ver app/interfaces/CLAUDE.md y CLAUDE.md §9.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ApoderadoOut(BaseModel):
    identificacion: str
    nombre: str
    fecha_asignacion: datetime
    estado: str


class DocumentoOut(BaseModel):
    link: str
    tipo: str | None = None
    fecha_notificacion: datetime | None = None
    fecha_creacion: datetime | None = None
    nombre_archivo: str | None = None


class ExpedienteOut(BaseModel):
    numero_proceso: str
    tipo_proceso: str | None = None
    solicitante: str | None = None
    despacho: str | None = None
    estado: str | None = None
    fecha_registro: datetime | None = None
    helena_tema: str | None = None
    helena_subtema: str | None = None
    apoderado_contraparte: str | None = None
    secretaria_generadora: str | None = None
    cuantia: Decimal | None = None
    cedula_abogado_activo: str | None = None
    apoderados: list[ApoderadoOut] = Field(default_factory=list)
    documentos: list[DocumentoOut] = Field(default_factory=list)
