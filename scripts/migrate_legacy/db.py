"""Apertura de la BD legada y ejecución transaccional contra la BD nueva."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from sqlalchemy import Engine, Executable


def abrir_legacy(path: Path) -> sqlite3.Connection:
    """Abre la BD legada en modo SOLO LECTURA. Nunca se escribe aquí (R-06)."""
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def ejecutar(engine: Engine, stmt: Executable, dry_run: bool) -> None:
    """Ejecuta un statement en transacción propia: commit real o rollback
    explícito, nunca ambiguo (evita dejar filas fantasma si `dry_run=True`).
    """
    conn = engine.connect()
    trans = conn.begin()
    try:
        conn.execute(stmt)
    except Exception:
        trans.rollback()
        conn.close()
        raise
    if dry_run:
        trans.rollback()
    else:
        trans.commit()
    conn.close()
