"""Schema Pydantic para GET /sync/status/{job_id}.

Ver app/interfaces/CLAUDE.md y CLAUDE.md §9.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SyncStatusOut(BaseModel):
    job_id: str
    cedula_abogado: str
    estado: str
    iniciado_at: datetime
    fecha_desde: datetime | None = None
    fecha_hasta: datetime | None = None
    finalizado_at: datetime | None = None
    resumen_json: str | None = None
