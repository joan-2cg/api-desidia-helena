"""Entidad Proceso. Agregado raíz de la integración con Helena.

Ver app/domain/CLAUDE.md e invariantes.
Referencias:
  - RF-01, RF-05, RF-07
  - RN-04 (solo procesos en gestión en V1)
  - RN-05 (puede cambiar de abogado)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.domain.entities.apoderado import Apoderado
from app.domain.entities.asignacion import Asignacion
from app.domain.entities.documento import Documento


@dataclass(frozen=True, slots=True)
class Proceso:
    """Proceso judicial. Ver docs/glossary.md para definiciones."""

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
    fetched_at: datetime | None = None
    asignaciones: tuple[Asignacion, ...] = field(default_factory=tuple)
    documentos: tuple[Documento, ...] = field(default_factory=tuple)
    apoderados_helena: tuple[Apoderado, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.numero_proceso:
            raise ValueError("Proceso.numero_proceso no puede estar vacío")

    def esta_en_gestion(self) -> bool:
        """RF-07 + RN-04: solo procesos 'en gestión' en V1."""
        if self.estado is None:
            return False
        return self.estado.strip().upper() not in ("FINALIZADO", "ARCHIVADO", "TERMINADO")

    def asignacion_activa(self) -> Asignacion | None:
        """RN-05: retorna la asignación activa (única)."""
        for a in self.asignaciones:
            if a.es_activa():
                return a
        return None
