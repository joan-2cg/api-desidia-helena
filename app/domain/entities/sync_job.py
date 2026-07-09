"""Entidad SyncJob. Trazabilidad de sincronizaciones (RNF-09, RNF-10).

Ver app/domain/CLAUDE.md. Permite:
  - Prevenir sync duplicado concurrente para la misma cédula (RNF-09,
    excepción `SyncYaEnCurso`).
  - Consultar el estado de una sincronización en curso o pasada
    (`GET /api/v1/sync/status/{job_id}`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

ESTADOS_VALIDOS = frozenset({"en_progreso", "completado", "error"})


@dataclass(frozen=True, slots=True)
class SyncJob:
    job_id: str
    cedula_abogado: str
    estado: str
    iniciado_at: datetime
    fecha_desde: datetime | None = None
    fecha_hasta: datetime | None = None
    finalizado_at: datetime | None = None
    resumen_json: str | None = None

    def __post_init__(self) -> None:
        if not self.job_id:
            raise ValueError("SyncJob.job_id no puede estar vacío")
        if self.estado not in ESTADOS_VALIDOS:
            raise ValueError(f"SyncJob.estado inválido: '{self.estado}'")

    def esta_en_curso(self) -> bool:
        return self.estado == "en_progreso"
