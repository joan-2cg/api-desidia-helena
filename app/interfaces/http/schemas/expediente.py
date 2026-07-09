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

    # --- Heredados del schema legado (datos migrados del histórico) ---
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

    # --- Contrato real de Helena (confirmado 6 jul 2026) ---
    # Sin estos campos el expediente sale incompleto (RF-01) aunque la BD y
    # el dominio ya los tengan — ver hallazgo 2026-07-07.
    id_helena: int | None = None
    radicado23: str | None = None
    fecha_radicacion: datetime | None = None
    fecha_demanda: datetime | None = None
    id_juzgado: str | None = None
    juzgado: str | None = None
    id_tipo_proceso: int | None = None
    id_tipo_asunto: int | None = None
    tipo_asunto: str | None = None
    id_rol: int | None = None
    rol: str | None = None
    id_demanda: int | None = None
    demanda: str | None = None
    id_estado: int | None = None
    jurisdiccion: str | None = None
    id_jurisdiccion: int | None = None
    tipo_cuantia: str | None = None
    id_tipo_cuantia: int | None = None
    id_secretaria: int | None = None
    id_accion: int | None = None
    cedula_parte: str | None = None
    nombre_parte: str | None = None
    id_lt: str | None = None
    cedula_abogado_parte: str | None = None
    nombre_abogado_parte: str | None = None
    nombre_abogado: str | None = None
    anio_decision: int | None = None
    """Años estimados que puede tomar resolverse el proceso (P-10, resuelto 7 jul)."""

    apoderados: list[ApoderadoOut] = Field(default_factory=list)
    documentos: list[DocumentoOut] = Field(default_factory=list)
