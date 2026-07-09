"""Etapa 5 — Documentos (desde Expediente_Helena)."""

from __future__ import annotations

import sqlite3

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert

from app.infrastructure.persistence.models import DocumentoModel
from app.shared.logging import get_logger

from .db import ejecutar
from .parsing import chunked, parse_fecha_iso
from .reporte import ReporteTabla

log = get_logger(__name__)

LOG_CADA_N_LOTES = 20


def migrar_documentos(
    legacy: sqlite3.Connection,
    engine: Engine,
    chunk_size: int,
    dry_run: bool,
    procesos_migrados: set[str],
) -> ReporteTabla:
    """Migra documentos. Es la tabla más grande (~356K filas en producción),
    por eso reporta progreso cada `LOG_CADA_N_LOTES` lotes.
    """
    reporte = ReporteTabla(nombre="documentos (desde Expediente_Helena)")
    filas = legacy.execute(
        "SELECT Numero_Proceso, Link, Tipo, Fecha_notificacion, Fecha_Creacion, "
        "Nombre_Archivo FROM Expediente_Helena"
    ).fetchall()
    reporte.leidas = len(filas)

    vistos: set[tuple[str, str]] = set()
    registros = []
    for fila in filas:
        np = fila["Numero_Proceso"]
        link = fila["Link"]
        if np not in procesos_migrados or not link:
            reporte.omitidas += 1
            continue
        clave = (np, link)
        if clave in vistos:
            continue
        vistos.add(clave)
        registros.append(
            {
                "numero_proceso": np,
                "link": link,
                "tipo": fila["Tipo"],
                "fecha_notificacion": parse_fecha_iso(fila["Fecha_notificacion"]),
                "fecha_creacion": parse_fecha_iso(fila["Fecha_Creacion"]),
                "nombre_archivo": fila["Nombre_Archivo"],
            }
        )

    for i, lote in enumerate(chunked(registros, chunk_size)):
        stmt = sqlite_upsert(DocumentoModel).values(list(lote))
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[DocumentoModel.numero_proceso, DocumentoModel.link]
        )
        ejecutar(engine, stmt, dry_run)
        reporte.migradas += len(lote)
        reporte.nuevas += len(lote)
        if i % LOG_CADA_N_LOTES == 0:
            log.info("documentos_progreso", lote=i, migrados_hasta_ahora=reporte.migradas)

    return reporte
