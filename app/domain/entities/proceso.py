"""Entidad Proceso. Agregado raíz de la integración con Helena.

Ver app/domain/CLAUDE.md e invariantes.
Referencias:
  - RF-01, RF-05, RF-07
  - RN-04 (solo procesos en gestión en V1)
  - RN-05 (puede cambiar de abogado)
  - RN-06 (cédula es la llave estable del abogado)

Campos confirmados con el contrato real de Helena (6 jul 2026, ver
`app/infrastructure/helena/CLAUDE.md`). `id_helena` es la clave estable que
usa Helena — nunca `radicado23`, que puede cambiar en medio del proceso.
Los campos heredados del schema legado (`solicitante`, `despacho`,
`helena_tema`, `helena_subtema`) se conservan porque ya tienen datos reales
migrados del histórico de Desidia; no forman parte del contrato nuevo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.domain.entities.apoderado import Apoderado
from app.domain.entities.asignacion import Asignacion
from app.domain.entities.documento import Documento

ESTADOS_FUERA_DE_GESTION = frozenset({"finalizado", "archivado", "terminado"})


@dataclass(frozen=True, slots=True)
class Proceso:
    """Proceso judicial. Ver docs/glossary.md para definiciones."""

    numero_proceso: str

    # --- Heredados del schema legado (datos ya migrados) ---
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
    fetched_at: datetime | None = None
    asignaciones: tuple[Asignacion, ...] = field(default_factory=tuple)
    documentos: tuple[Documento, ...] = field(default_factory=tuple)
    apoderados_helena: tuple[Apoderado, ...] = field(default_factory=tuple)

    # --- Contrato real de Helena (confirmado 6 jul 2026) ---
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
    """Años estimados que puede tomar resolverse el proceso (P-10, resuelto
    7 jul con Erik). `division`/`id_accion` se confirmaron irrelevantes y
    Helena dejó de enviarlos — `id_accion` queda como campo muerto nullable."""

    def __post_init__(self) -> None:
        if not self.numero_proceso:
            raise ValueError("Proceso.numero_proceso no puede estar vacío")

    def esta_en_gestion(self) -> bool:
        """RF-07 + RN-04: solo procesos 'en gestión' en V1.

        Helena reporta el estado en minúsculas con tilde (ej. "gestión"),
        a diferencia de los ejemplos capitalizados del ADR-0005 — la
        comparación es insensible a mayúsculas/minúsculas.
        """
        if self.estado is None:
            return False
        return self.estado.strip().lower() not in ESTADOS_FUERA_DE_GESTION

    def asignacion_activa(self) -> Asignacion | None:
        """RN-05: retorna la asignación activa (única)."""
        for a in self.asignaciones:
            if a.es_activa():
                return a
        return None
