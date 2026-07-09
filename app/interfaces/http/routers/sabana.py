"""POST /api/v1/sabana/sync, GET /api/v1/sabana. RF-02 a RF-05. CLAUDE.md §9."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.use_cases.listar_procesos import ListarProcesos
from app.application.use_cases.sync_sabana import SyncSabana
from app.interfaces.http.dependencies import get_use_case_listar_procesos, get_use_case_sync
from app.interfaces.http.schemas.sabana import ProcesoResumenOut, SyncSabanaIn, SyncSabanaOut

router = APIRouter()


@router.get(
    "/sabana",
    response_model=list[ProcesoResumenOut],
    summary="Sábana plana completa de todos los procesos ya sincronizados (RF-05)",
)
async def listar_sabana(
    use_case: Annotated[ListarProcesos, Depends(get_use_case_listar_procesos)],
) -> list[ProcesoResumenOut]:
    procesos = await use_case.execute()
    return [
        ProcesoResumenOut(
            numero_proceso=p.numero_proceso,
            tipo_proceso=p.tipo_proceso,
            despacho=p.despacho,
            estado=p.estado,
            cedula_abogado_activo=p.cedula_abogado_activo,
            nombre_abogado=p.nombre_abogado,
            fecha_radicacion=p.fecha_radicacion,
            cuantia=p.cuantia,
            id_helena=p.id_helena,
        )
        for p in procesos
    ]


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
