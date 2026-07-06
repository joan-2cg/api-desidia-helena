"""Etapa 2 y 3 — mapa de asignación activa, y Procesos (RN-04).

RN-04 (solo procesos "en gestión"): el vocabulario REAL de `Helena.Estado`
es {cerrado, cobro, finalización proceso, gestión, pago} — NINGUNO coincide
con el vocabulario que asume `Proceso.esta_en_gestion()` (FINALIZADO/
ARCHIVADO/TERMINADO, ver ADR-0005). Este módulo filtra en el ORIGEN: solo
migra filas con Estado == "gestión" y las normaliza a "Activo" en el schema
nuevo, que sí es compatible con `esta_en_gestion()`.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert

from app.infrastructure.persistence.models import ProcesoModel

from .db import ejecutar
from .parsing import chunked, parse_cuantia, parse_fecha_asignacion, parse_fecha_dmy
from .reporte import ReporteTabla

ESTADO_EN_GESTION_LEGACY = "gestión"
ESTADO_NUEVO_ACTIVO = "Activo"


def construir_mapa_asignacion_activa(
    legacy: sqlite3.Connection, cedulas_validas: dict[str, str]
) -> dict[str, str]:
    """Para cada Numero_Proceso, determina la cédula con la asignación activa
    más reciente (RN-05). Usado para poblar `procesos.cedula_abogado_activo`.
    """
    filas = legacy.execute(
        "SELECT Numero_Proceso, Identificacion, Fecha_Asignacion, Estado FROM Apoderados"
    ).fetchall()

    activa_por_proceso: dict[str, tuple[datetime, str]] = {}
    for fila in filas:
        identificacion = (fila["Identificacion"] or "").strip()
        if identificacion not in cedulas_validas:
            continue
        if (fila["Estado"] or "").strip() != "Activo":
            continue
        fecha = parse_fecha_asignacion(fila["Fecha_Asignacion"])
        if fecha is None:
            continue
        numero_proceso = fila["Numero_Proceso"]
        actual = activa_por_proceso.get(numero_proceso)
        if actual is None or fecha > actual[0]:
            activa_por_proceso[numero_proceso] = (fecha, identificacion)

    return {np: cedula for np, (_, cedula) in activa_por_proceso.items()}


def migrar_procesos(
    legacy: sqlite3.Connection,
    engine: Engine,
    chunk_size: int,
    dry_run: bool,
    mapa_activa: dict[str, str],
    limit: int | None,
) -> tuple[ReporteTabla, set[str]]:
    """Migra procesos con Estado == 'gestión' (RN-04). Retorna el reporte y
    el conjunto de numero_proceso migrados (usado para filtrar asignaciones
    y documentos huérfanos en las etapas siguientes).
    """
    reporte = ReporteTabla(nombre="procesos (Helena + Data_Proceso, filtrado RN-04)")
    query = """
        SELECT h.Numero_Proceso, h.Tipo_Proceso, h.Solicitante, h.Despacho,
               h.Estado, h.Fecha,
               d.Helena_Tema, d.Helena_Subtema, d.Apoderado_Contraparte,
               d.Secretaria_Generadora, d.Cuantia
        FROM Helena h
        LEFT JOIN Data_Proceso d ON d.Numero_Proceso = h.Numero_Proceso
    """
    filas = legacy.execute(query).fetchall()
    reporte.leidas = len(filas)

    ahora = datetime.now(UTC)
    migrados: set[str] = set()
    registros = []
    for fila in filas:
        if (fila["Estado"] or "").strip().lower() != ESTADO_EN_GESTION_LEGACY:
            reporte.omitidas += 1
            continue
        np = fila["Numero_Proceso"]
        migrados.add(np)
        registros.append(
            {
                "numero_proceso": np,
                "tipo_proceso": fila["Tipo_Proceso"],
                "solicitante": fila["Solicitante"],
                "despacho": fila["Despacho"],
                "estado": ESTADO_NUEVO_ACTIVO,
                "fecha_registro": parse_fecha_dmy(fila["Fecha"]),
                "helena_tema": fila["Helena_Tema"],
                "helena_subtema": fila["Helena_Subtema"],
                "apoderado_contraparte": fila["Apoderado_Contraparte"],
                "secretaria_generadora": fila["Secretaria_Generadora"],
                "cuantia": parse_cuantia(fila["Cuantia"]),
                "cedula_abogado_activo": mapa_activa.get(np),
                "fetched_at": ahora,
            }
        )
        if limit and len(registros) >= limit:
            break

    for lote in chunked(registros, chunk_size):
        stmt = sqlite_upsert(ProcesoModel).values(list(lote))
        stmt = stmt.on_conflict_do_update(
            index_elements=[ProcesoModel.numero_proceso],
            set_={
                "estado": stmt.excluded.estado,
                "cedula_abogado_activo": stmt.excluded.cedula_abogado_activo,
                "fetched_at": stmt.excluded.fetched_at,
            },
        )
        ejecutar(engine, stmt, dry_run)
        reporte.migradas += len(lote)
        reporte.nuevas += len(lote)

    return reporte, migrados
