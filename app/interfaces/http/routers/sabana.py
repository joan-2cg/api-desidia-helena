"""POST /api/v1/sabana/sync. RF-02, RF-03, RF-04. CLAUDE.md §9."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.use_cases.sync_sabana import SyncSabana
from app.interfaces.http.dependencies import get_use_case_sync
from app.interfaces.http.schemas.sabana import SyncSabanaIn, SyncSabanaOut

router = APIRouter()


@router.post(
    "/sabana/sync",
    response_model=SyncSabanaOut,
    summary="Sincroniza sábana por cédula + rango de fechas (RF-02, RF-03, RF-04)",
)
async def sync_sabana(
    body: SyncSabanaIn,
    use_case: Annotated[SyncSabana, Depends(get_use_case_sync)],
) -> SyncSabanaOut:
    resumen = await use_case.execute(
        cedula_abogado=body.cedula_abogado,
        fecha_desde=body.fecha_desde,
        fecha_hasta=body.fecha_hasta,
    )
    return SyncSabanaOut(
        job_id=resumen.job_id,
        cedula_abogado=body.cedula_abogado,
        procesos_recibidos=resumen.procesos_recibidos,
        procesos_nuevos=resumen.procesos_nuevos,
        procesos_actualizados=resumen.procesos_actualizados,
        warnings=resumen.warnings,
    )
