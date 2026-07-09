"""GET /api/v1/sync/status/{job_id}. RNF-10. CLAUDE.md §9."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.use_cases.get_sync_status import GetSyncStatus
from app.interfaces.http.dependencies import get_use_case_sync_status
from app.interfaces.http.schemas.sync_status import SyncStatusOut

router = APIRouter()


@router.get(
    "/sync/status/{job_id}",
    response_model=SyncStatusOut,
    summary="Consulta el estado de un job de sincronización (RNF-10)",
)
async def get_sync_status(
    job_id: str,
    use_case: Annotated[GetSyncStatus, Depends(get_use_case_sync_status)],
) -> SyncStatusOut:
    job = await use_case.execute(job_id)
    return SyncStatusOut(
        job_id=job.job_id,
        cedula_abogado=job.cedula_abogado,
        estado=job.estado,
        iniciado_at=job.iniciado_at,
        fecha_desde=job.fecha_desde,
        fecha_hasta=job.fecha_hasta,
        finalizado_at=job.finalizado_at,
        resumen_json=job.resumen_json,
    )
