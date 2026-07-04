"""SCHEMA REESTRUCTURADO de la BD de Desidia.

**Este archivo ES la reestructuración de la base de datos.**
Ver ADR 0002 y app/infrastructure/persistence/CLAUDE.md §"Schema nuevo vs viejo".

Diferencias clave respecto al schema legado (ver diccionario Excel):
  1. Nombres consistentes en snake_case. Elimina inconsistencia
     NumeroProceso (Actuaciones) vs Numero_Proceso (resto).
  2. Foreign Keys DECLARADAS y activas con ondelete explícito.
  3. Fechas como DateTime(timezone=True), no TEXT.
  4. Cuantía como Numeric(18, 2), no TEXT.
  5. Cédula del abogado como PK (era Id_Abogado autoincrement).
  6. Asignacion como tabla histórica (RN-05) reemplaza vieja Apoderados
     mal concebida que Erik detectó (21:13).
  7. Se eliminan columnas muertas (0% de completitud en diccionario):
     - Actuaciones.Fecha_inicia_Termino / Fecha_finaliza_Termino
     - Data_Proceso.Link_Exp_Rama / Link_Litigio
     - Sentencias.Tramite / Estado
     - current_user.Helena_pwrd / Samai_pwrd (credenciales en keyring)
  8. Nueva tabla audit_log para cumplimiento Ley 1581 (RNF-07).
  9. Nueva tabla sync_jobs para trazabilidad de sync (RNF-10).

Alembic genera migraciones a partir de estos modelos con:
    alembic revision --autogenerate -m "descripcion"
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarativa. Todas las tablas heredan de aquí."""


# ---------------------------------------------------------------------------
# Abogado
# ---------------------------------------------------------------------------
class AbogadoModel(Base):
    """Catálogo de abogados. RN-06: cédula es la PK."""

    __tablename__ = "abogados"

    cedula: Mapped[str] = mapped_column(String(20), primary_key=True)
    nombres: Mapped[str] = mapped_column(String(200), nullable=False)
    tarjeta_profesional: Mapped[Optional[str]] = mapped_column(String(50))
    correo: Mapped[Optional[str]] = mapped_column(String(200))
    genero: Mapped[Optional[str]] = mapped_column(String(20))
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    asignaciones: Mapped[list["AsignacionModel"]] = relationship(
        back_populates="abogado", cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# Proceso (fusiona Helena + Data_Proceso viejas)
# ---------------------------------------------------------------------------
class ProcesoModel(Base):
    __tablename__ = "procesos"

    numero_proceso: Mapped[str] = mapped_column(String(50), primary_key=True)
    tipo_proceso: Mapped[Optional[str]] = mapped_column(String(50))
    solicitante: Mapped[Optional[str]] = mapped_column(String(300))
    despacho: Mapped[Optional[str]] = mapped_column(String(300))
    estado: Mapped[Optional[str]] = mapped_column(String(50))
    fecha_registro: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    helena_tema: Mapped[Optional[str]] = mapped_column(String(200))
    helena_subtema: Mapped[Optional[str]] = mapped_column(String(200))
    apoderado_contraparte: Mapped[Optional[str]] = mapped_column(String(300))
    secretaria_generadora: Mapped[Optional[str]] = mapped_column(String(200))
    cuantia: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    cedula_abogado_activo: Mapped[Optional[str]] = mapped_column(
        ForeignKey("abogados.cedula", ondelete="SET NULL")
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    asignaciones: Mapped[list["AsignacionModel"]] = relationship(
        back_populates="proceso",
        cascade="all, delete-orphan",
        primaryjoin="ProcesoModel.numero_proceso == AsignacionModel.numero_proceso",
    )
    documentos: Mapped[list["DocumentoModel"]] = relationship(
        back_populates="proceso", cascade="all, delete-orphan"
    )


Index("ix_procesos_estado", ProcesoModel.estado)
Index("ix_procesos_cedula_abogado_activo", ProcesoModel.cedula_abogado_activo)
Index("ix_procesos_fecha_registro", ProcesoModel.fecha_registro)


# ---------------------------------------------------------------------------
# Asignacion — reemplaza Apoderados vieja (mal concebida)
# ---------------------------------------------------------------------------
class AsignacionModel(Base):
    """Histórico de asignaciones abogado ↔ proceso. RN-05."""

    __tablename__ = "asignaciones"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    numero_proceso: Mapped[str] = mapped_column(
        ForeignKey("procesos.numero_proceso", ondelete="CASCADE"), nullable=False
    )
    cedula_abogado: Mapped[str] = mapped_column(
        ForeignKey("abogados.cedula", ondelete="RESTRICT"), nullable=False
    )
    fecha_asignacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    fecha_fin: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(30), nullable=False)

    proceso: Mapped["ProcesoModel"] = relationship(
        back_populates="asignaciones",
        primaryjoin="AsignacionModel.numero_proceso == ProcesoModel.numero_proceso",
    )
    abogado: Mapped["AbogadoModel"] = relationship(back_populates="asignaciones")

    __table_args__ = (
        UniqueConstraint(
            "numero_proceso", "cedula_abogado", "fecha_asignacion",
            name="uq_asignacion_unica",
        ),
        Index("ix_asignaciones_cedula_fecha", "cedula_abogado", "fecha_asignacion"),
    )


# ---------------------------------------------------------------------------
# Documento — reemplaza Expediente_Helena vieja
# ---------------------------------------------------------------------------
class DocumentoModel(Base):
    __tablename__ = "documentos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    numero_proceso: Mapped[str] = mapped_column(
        ForeignKey("procesos.numero_proceso", ondelete="CASCADE"), nullable=False
    )
    link: Mapped[str] = mapped_column(String(500), nullable=False)
    tipo: Mapped[Optional[str]] = mapped_column(String(100))
    fecha_notificacion: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    fecha_creacion: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    nombre_archivo: Mapped[Optional[str]] = mapped_column(String(300))

    proceso: Mapped["ProcesoModel"] = relationship(back_populates="documentos")

    __table_args__ = (
        UniqueConstraint("numero_proceso", "link", name="uq_documento_unico"),
        Index("ix_documentos_proceso", "numero_proceso"),
    )


# ---------------------------------------------------------------------------
# SyncJob — trazabilidad de sync (RNF-10)
# ---------------------------------------------------------------------------
class SyncJobModel(Base):
    """Registro de operaciones de sync. Sirve para SYNC_YA_EN_CURSO y auditoría."""

    __tablename__ = "sync_jobs"

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)  # uuid corto
    cedula_abogado: Mapped[str] = mapped_column(String(20), nullable=False)
    fecha_desde: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    fecha_hasta: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(20), nullable=False)
    iniciado_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finalizado_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resumen_json: Mapped[Optional[str]] = mapped_column(String)


# ---------------------------------------------------------------------------
# AuditLog — cumplimiento Ley 1581 (RNF-07)
# ---------------------------------------------------------------------------
class AuditLogModel(Base):
    """Auditoría de accesos a PII. Retención 5 años.

    Se llena por middleware en interfaces/http/. Ver P-08 (validación con Legal).
    """

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(200), nullable=False)
    usuario_local: Mapped[Optional[str]] = mapped_column(String(100))
    numero_proceso_consultado: Mapped[Optional[str]] = mapped_column(String(50))
    cedula_consultada: Mapped[Optional[str]] = mapped_column(String(20))
    resultado: Mapped[str] = mapped_column(String(30), nullable=False)  # ok | error
    latencia_ms: Mapped[Optional[int]] = mapped_column()
