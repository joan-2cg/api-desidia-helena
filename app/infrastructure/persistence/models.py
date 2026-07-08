from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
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

    # Nombre distinto de la tabla legada `Abogados` de Desidia: SQLite compara
    # nombres de tabla sin distinguir mayúsculas/minúsculas, así que "abogados"
    # y "Abogados" colisionan en el mismo gestion_juridica.db (D-12). Ver
    # hallazgo 2026-07-08 en docs/diario.md.
    __tablename__ = "abogados_helena"

    cedula: Mapped[str] = mapped_column(String(20), primary_key=True)
    nombres: Mapped[str] = mapped_column(String(200), nullable=False)
    tarjeta_profesional: Mapped[str | None] = mapped_column(String(50))
    correo: Mapped[str | None] = mapped_column(String(200))
    genero: Mapped[str | None] = mapped_column(String(20))
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    asignaciones: Mapped[list[AsignacionModel]] = relationship(
        back_populates="abogado", cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# Proceso (fusiona Helena + Data_Proceso viejas)
# ---------------------------------------------------------------------------
class ProcesoModel(Base):
    __tablename__ = "procesos"

    numero_proceso: Mapped[str] = mapped_column(String(50), primary_key=True)
    tipo_proceso: Mapped[str | None] = mapped_column(String(50))
    solicitante: Mapped[str | None] = mapped_column(String(300))
    despacho: Mapped[str | None] = mapped_column(String(300))
    estado: Mapped[str | None] = mapped_column(String(50))
    fecha_registro: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    helena_tema: Mapped[str | None] = mapped_column(String(200))
    helena_subtema: Mapped[str | None] = mapped_column(String(200))
    apoderado_contraparte: Mapped[str | None] = mapped_column(String(300))
    secretaria_generadora: Mapped[str | None] = mapped_column(String(200))
    cuantia: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    cedula_abogado_activo: Mapped[str | None] = mapped_column(
        ForeignKey("abogados_helena.cedula", ondelete="SET NULL")
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # --- Contrato real de Helena (confirmado 6 jul 2026) ---
    # Aditivas, nullable: no rompen procesos ya migrados del histórico legado.
    id_helena: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    radicado23: Mapped[str | None] = mapped_column(String(23))
    fecha_radicacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_demanda: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    id_juzgado: Mapped[str | None] = mapped_column(String(20))
    juzgado: Mapped[str | None] = mapped_column(String(300))
    id_tipo_proceso: Mapped[int | None] = mapped_column(Integer)
    id_tipo_asunto: Mapped[int | None] = mapped_column(Integer)
    tipo_asunto: Mapped[str | None] = mapped_column(String(200))
    id_rol: Mapped[int | None] = mapped_column(Integer)
    rol: Mapped[str | None] = mapped_column(String(100))
    id_demanda: Mapped[int | None] = mapped_column(Integer)
    demanda: Mapped[str | None] = mapped_column(String(100))
    id_estado: Mapped[int | None] = mapped_column(Integer)
    jurisdiccion: Mapped[str | None] = mapped_column(String(100))
    id_jurisdiccion: Mapped[int | None] = mapped_column(Integer)
    tipo_cuantia: Mapped[str | None] = mapped_column(String(50))
    id_tipo_cuantia: Mapped[int | None] = mapped_column(Integer)
    id_secretaria: Mapped[int | None] = mapped_column(Integer)
    id_accion: Mapped[int | None] = mapped_column(Integer)
    cedula_parte: Mapped[str | None] = mapped_column(String(20))
    nombre_parte: Mapped[str | None] = mapped_column(String(300))
    id_lt: Mapped[str | None] = mapped_column(String(20))
    cedula_abogado_parte: Mapped[str | None] = mapped_column(String(20))
    nombre_abogado_parte: Mapped[str | None] = mapped_column(String(300))
    nombre_abogado: Mapped[str | None] = mapped_column(String(300))
    anio_decision: Mapped[int | None] = mapped_column(Integer)

    asignaciones: Mapped[list[AsignacionModel]] = relationship(
        back_populates="proceso",
        cascade="all, delete-orphan",
        primaryjoin="ProcesoModel.numero_proceso == AsignacionModel.numero_proceso",
    )
    documentos: Mapped[list[DocumentoModel]] = relationship(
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
        ForeignKey("abogados_helena.cedula", ondelete="RESTRICT"), nullable=False
    )
    fecha_asignacion: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fecha_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(30), nullable=False)

    proceso: Mapped[ProcesoModel] = relationship(
        back_populates="asignaciones",
        primaryjoin="AsignacionModel.numero_proceso == ProcesoModel.numero_proceso",
    )
    abogado: Mapped[AbogadoModel] = relationship(back_populates="asignaciones")

    __table_args__ = (
        UniqueConstraint(
            "numero_proceso",
            "cedula_abogado",
            "fecha_asignacion",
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
    tipo: Mapped[str | None] = mapped_column(String(100))
    fecha_notificacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_creacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    nombre_archivo: Mapped[str | None] = mapped_column(String(300))

    proceso: Mapped[ProcesoModel] = relationship(back_populates="documentos")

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
    fecha_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(20), nullable=False)
    iniciado_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finalizado_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resumen_json: Mapped[str | None] = mapped_column(String)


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
    usuario_local: Mapped[str | None] = mapped_column(String(100))
    numero_proceso_consultado: Mapped[str | None] = mapped_column(String(50))
    cedula_consultada: Mapped[str | None] = mapped_column(String(20))
    resultado: Mapped[str] = mapped_column(String(30), nullable=False)  # ok | error
    latencia_ms: Mapped[int | None] = mapped_column()
