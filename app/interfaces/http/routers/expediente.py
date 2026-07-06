"""GET /api/v1/expediente/{numero_proceso}. RF-01. CLAUDE.md §9."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.use_cases.get_expediente import GetExpediente
from app.interfaces.http.dependencies import get_use_case_expediente
from app.interfaces.http.schemas.expediente import (
    ApoderadoOut,
    DocumentoOut,
    ExpedienteOut,
)

router = APIRouter()


@router.get(
    "/expediente/{numero_proceso}",
    response_model=ExpedienteOut,
    summary="Consulta expediente por ID de proceso (RF-01)",
)
async def get_expediente(
    numero_proceso: str,
    use_case: Annotated[GetExpediente, Depends(get_use_case_expediente)],
) -> ExpedienteOut:
    proceso = await use_case.execute(numero_proceso)
    return ExpedienteOut(
        numero_proceso=proceso.numero_proceso,
        tipo_proceso=proceso.tipo_proceso,
        solicitante=proceso.solicitante,
        despacho=proceso.despacho,
        estado=proceso.estado,
        fecha_registro=proceso.fecha_registro,
        helena_tema=proceso.helena_tema,
        helena_subtema=proceso.helena_subtema,
        apoderado_contraparte=proceso.apoderado_contraparte,
        secretaria_generadora=proceso.secretaria_generadora,
        cuantia=proceso.cuantia,
        cedula_abogado_activo=proceso.cedula_abogado_activo,
        apoderados=[
            ApoderadoOut(
                identificacion=a.identificacion,
                nombre=a.nombre,
                fecha_asignacion=a.fecha_asignacion,
                estado=a.estado,
            )
            for a in proceso.apoderados_helena
        ],
        documentos=[
            DocumentoOut(
                link=d.link,
                tipo=d.tipo,
                fecha_notificacion=d.fecha_notificacion,
                fecha_creacion=d.fecha_creacion,
                nombre_archivo=d.nombre_archivo,
            )
            for d in proceso.documentos
        ],
    )
