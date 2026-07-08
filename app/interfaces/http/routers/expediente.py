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
        id_helena=proceso.id_helena,
        radicado23=proceso.radicado23,
        fecha_radicacion=proceso.fecha_radicacion,
        fecha_demanda=proceso.fecha_demanda,
        id_juzgado=proceso.id_juzgado,
        juzgado=proceso.juzgado,
        id_tipo_proceso=proceso.id_tipo_proceso,
        id_tipo_asunto=proceso.id_tipo_asunto,
        tipo_asunto=proceso.tipo_asunto,
        id_rol=proceso.id_rol,
        rol=proceso.rol,
        id_demanda=proceso.id_demanda,
        demanda=proceso.demanda,
        id_estado=proceso.id_estado,
        jurisdiccion=proceso.jurisdiccion,
        id_jurisdiccion=proceso.id_jurisdiccion,
        tipo_cuantia=proceso.tipo_cuantia,
        id_tipo_cuantia=proceso.id_tipo_cuantia,
        id_secretaria=proceso.id_secretaria,
        id_accion=proceso.id_accion,
        cedula_parte=proceso.cedula_parte,
        nombre_parte=proceso.nombre_parte,
        id_lt=proceso.id_lt,
        cedula_abogado_parte=proceso.cedula_abogado_parte,
        nombre_abogado_parte=proceso.nombre_abogado_parte,
        nombre_abogado=proceso.nombre_abogado,
        anio_decision=proceso.anio_decision,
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
