from __future__ import annotations

import sqlite3
import unicodedata
from collections import defaultdict

from sqlalchemy import Engine, select, update

from app.infrastructure.persistence.models import AbogadoModel

from .db import ejecutar
from .parsing import chunked
from .reporte import ReporteTabla


def _normalizar(nombre: str) -> str:
    """Mayúsculas, sin tildes, espacios colapsados — para cruzar por nombre."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", nombre) if not unicodedata.combining(c)
    )
    return " ".join(sin_tildes.upper().split())


def enriquecer_abogados(
    legacy: sqlite3.Connection, engine: Engine, chunk_size: int, dry_run: bool
) -> ReporteTabla:
    reporte = ReporteTabla(nombre="abogados (enriquecimiento TP/correo/genero)")

    filas_legacy = legacy.execute("SELECT Nombres, TP, correo, Genero FROM Abogados").fetchall()
    reporte.leidas = len(filas_legacy)

    with engine.connect() as conn:
        existentes = conn.execute(select(AbogadoModel.cedula, AbogadoModel.nombres)).fetchall()

    nombre_a_cedulas: dict[str, list[str]] = defaultdict(list)
    for cedula, nombres in existentes:
        nombre_a_cedulas[_normalizar(nombres)].append(cedula)

    actualizaciones: list[dict[str, str | None]] = []
    for fila in filas_legacy:
        tp = (fila["TP"] or "").strip() or None
        correo = (fila["correo"] or "").strip() or None
        genero = (fila["Genero"] or "").strip() or None
        nombre_legacy = fila["Nombres"] or "(sin nombre)"

        if not (tp or correo or genero):
            reporte.omitidas += 1
            reporte.warnings.append(f"'{nombre_legacy}': sin TP/correo/Genero en origen")
            continue

        candidatos = nombre_a_cedulas.get(_normalizar(nombre_legacy), [])
        if len(candidatos) == 0:
            reporte.omitidas += 1
            reporte.warnings.append(f"'{nombre_legacy}': sin match en abogados migrados")
            continue
        if len(candidatos) > 1:
            reporte.omitidas += 1
            reporte.warnings.append(
                f"'{nombre_legacy}': match ambiguo ({len(candidatos)} cédulas) — revisión manual"
            )
            continue

        actualizaciones.append(
            {
                "cedula": candidatos[0],
                "tarjeta_profesional": tp,
                "correo": correo,
                "genero": genero,
            }
        )

    for lote in chunked(actualizaciones, chunk_size):
        for item in lote:
            stmt = (
                update(AbogadoModel)
                .where(AbogadoModel.cedula == item["cedula"])
                .values(
                    tarjeta_profesional=item["tarjeta_profesional"],
                    correo=item["correo"],
                    genero=item["genero"],
                )
            )
            ejecutar(engine, stmt, dry_run)
        reporte.migradas += len(lote)
        reporte.actualizadas += len(lote)

    return reporte
