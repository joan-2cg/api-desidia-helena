"""Etapa 1 — Abogados, construidos desde Apoderados.Identificacion.

P-01/P-02 (cédula del abogado): la tabla vieja `Abogados` NO tiene columna
de cédula (solo `Id_Abogado` autoincrement y `TP`). En cambio,
`Apoderados.Identificacion` sí trae valores con forma de cédula colombiana
en la mayoría de los casos. Este módulo construye el catálogo `abogados`
a partir de `Apoderados` (Identificacion + Nombre más frecuente), NO desde
la tabla vieja `Abogados`. Filas con `Identificacion` no numérica o fuera
de rango (6-12 dígitos) se omiten y se reportan como warning — ej. el
valor centinela "saneamientosistema" visto en los datos reales.
"""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert

from app.infrastructure.persistence.models import AbogadoModel

from .db import ejecutar
from .parsing import CEDULA_RE, chunked
from .reporte import ReporteTabla


def migrar_abogados(
    legacy: sqlite3.Connection, engine: Engine, chunk_size: int, dry_run: bool
) -> tuple[ReporteTabla, dict[str, str]]:
    """Construye el catálogo `abogados` a partir de `Apoderados`.

    Retorna el reporte y un mapa {identificacion_normalizada: nombre_elegido}
    de las cédulas válidas, reutilizado por las etapas siguientes.
    """
    reporte = ReporteTabla(nombre="abogados (desde Apoderados)")
    filas = legacy.execute(
        "SELECT Identificacion, Nombre FROM Apoderados WHERE Identificacion IS NOT NULL"
    ).fetchall()
    reporte.leidas = len(filas)

    nombres_por_cedula: dict[str, Counter[str]] = defaultdict(Counter)
    invalidas: Counter[str] = Counter()

    for fila in filas:
        identificacion = (fila["Identificacion"] or "").strip()
        if not CEDULA_RE.match(identificacion):
            invalidas[identificacion] += 1
            continue
        nombre = (fila["Nombre"] or "").strip().title()
        nombres_por_cedula[identificacion][nombre] += 1

    if invalidas:
        muestra = ", ".join(f"'{v}' (x{c})" for v, c in invalidas.most_common(5))
        reporte.warnings.append(
            f"{sum(invalidas.values())} filas con Identificacion no válida como cédula "
            f"(no numérica o fuera de 6-12 dígitos). Muestra: {muestra}"
        )

    cedula_a_nombre = {
        cedula: contador.most_common(1)[0][0] for cedula, contador in nombres_por_cedula.items()
    }
    ahora = datetime.now(UTC)
    registros = [
        {"cedula": cedula, "nombres": nombre, "activo": True, "fetched_at": ahora}
        for cedula, nombre in cedula_a_nombre.items()
    ]

    for lote in chunked(registros, chunk_size):
        stmt = sqlite_upsert(AbogadoModel).values(list(lote))
        stmt = stmt.on_conflict_do_update(
            index_elements=[AbogadoModel.cedula],
            set_={"nombres": stmt.excluded.nombres, "fetched_at": stmt.excluded.fetched_at},
        )
        ejecutar(engine, stmt, dry_run)
        reporte.migradas += len(lote)
        reporte.nuevas += len(lote)

    return reporte, cedula_a_nombre
