"""Etapa 4 — Asignaciones históricas (desde Apoderados, ver ADR-0001)."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert

from app.infrastructure.persistence.models import AsignacionModel

from .db import ejecutar
from .parsing import chunked, parse_fecha_asignacion
from .reporte import ReporteTabla


def migrar_asignaciones(
    legacy: sqlite3.Connection,
    engine: Engine,
    chunk_size: int,
    dry_run: bool,
    cedulas_validas: dict[str, str],
    procesos_migrados: set[str],
) -> ReporteTabla:
    """Migra el histórico de asignaciones abogado <-> proceso.

    Se omiten filas cuya cédula no es válida (ver `abogados.py`) o cuyo
    proceso no fue migrado (excluido por RN-04) — ambos casos son esperados,
    no errores.
    """
    reporte = ReporteTabla(nombre="asignaciones (desde Apoderados)")
    filas = legacy.execute(
        "SELECT Numero_Proceso, Identificacion, Fecha_Asignacion, Estado FROM Apoderados"
    ).fetchall()
    reporte.leidas = len(filas)

    vistos: set[tuple[str, str, datetime]] = set()
    registros = []
    for fila in filas:
        identificacion = (fila["Identificacion"] or "").strip()
        np = fila["Numero_Proceso"]
        if identificacion not in cedulas_validas or np not in procesos_migrados:
            reporte.omitidas += 1
            continue
        fecha = parse_fecha_asignacion(fila["Fecha_Asignacion"])
        if fecha is None:
            reporte.warnings.append(f"Fecha_Asignacion no parseable en proceso {np}")
            reporte.omitidas += 1
            continue
        clave = (np, identificacion, fecha)
        if clave in vistos:
            continue
        vistos.add(clave)
        estado = "Activo" if (fila["Estado"] or "").strip() == "Activo" else "Inactivo"
        registros.append(
            {
                "numero_proceso": np,
                "cedula_abogado": identificacion,
                "fecha_asignacion": fecha,
                "fecha_fin": None,
                "estado": estado,
            }
        )

    for lote in chunked(registros, chunk_size):
        stmt = sqlite_upsert(AsignacionModel).values(list(lote))
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[
                AsignacionModel.numero_proceso,
                AsignacionModel.cedula_abogado,
                AsignacionModel.fecha_asignacion,
            ]
        )
        ejecutar(engine, stmt, dry_run)
        reporte.migradas += len(lote)
        reporte.nuevas += len(lote)

    return reporte
