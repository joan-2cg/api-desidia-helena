"""Vacía las 6 tablas nuevas de esta API (procesos, asignaciones, documentos,
sync_jobs, audit_log, abogados_helena) sin tocar ni una fila de las tablas
legadas de Control Desidia.

Uso: "prueba de fuego" — validar de punta a punta que la sincronización con
Helena real vuelve a poblar la base desde cero, tal como lo vería un equipo
nuevo en su primera sincronización.

Siempre hace un backup con la API nativa de SQLite antes de borrar nada
(seguro incluso con el archivo en uso por Desidia, ver R-06). Sin --confirm
solo muestra cuántas filas se borrarían, no cambia nada.
"""

from __future__ import annotations

import os
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

_RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(_RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PROYECTO))
os.chdir(_RAIZ_PROYECTO)

try:
    import argparse

    from app.config import get_settings
    from app.shared.logging import configure_logging, get_logger
except ModuleNotFoundError as exc:
    print(
        f"[ERROR] Falta el módulo '{exc.name}'.\n"
        "¿Activaste el entorno virtual? En PowerShell:\n"
        "  .\\.venv\\Scripts\\Activate.ps1",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc

log = get_logger(__name__)

# Orden que respeta las FKs declaradas en models.py (aunque SQLite no las
# fuerce en este proyecto — ver R-10, mejor no depender de eso).
TABLAS_EN_ORDEN = [
    "documentos",
    "asignaciones",
    "sync_jobs",
    "audit_log",
    "procesos",
    "abogados_helena",
]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="Ruta a la BD a limpiar. Por defecto usa DB_PATH de .env.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Ejecuta el borrado de verdad. Sin esto solo muestra un preview.",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="NO recomendado. Salta el backup previo al borrado.",
    )
    return parser.parse_args()


def _contar_filas(con: sqlite3.Connection) -> dict[str, int]:
    return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLAS_EN_ORDEN}


def _hacer_backup(db_path: Path) -> Path:
    destino = db_path.parent / f"backup_pre_reset_{datetime.now(UTC):%Y%m%d_%H%M%S}.db"
    origen_con = sqlite3.connect(db_path)
    destino_con = sqlite3.connect(destino)
    origen_con.backup(destino_con)
    origen_con.close()
    destino_con.close()
    return destino


def main() -> None:
    args = _parse_args()
    configure_logging(get_settings().log_level)

    db_path = args.db_path or Path(get_settings().db_path or "data/api_desidia.db")
    if not db_path.exists():
        raise SystemExit(f"No existe el archivo: {db_path}")

    con = sqlite3.connect(db_path)
    antes = _contar_filas(con)
    con.close()

    print(f"\nBase de datos: {db_path}")
    print("Filas actuales en las 6 tablas nuevas:")
    for tabla, n in antes.items():
        print(f"  {tabla}: {n}")

    if not args.confirm:
        print(
            "\n[PREVIEW] No se borró nada. Corre de nuevo con --confirm para "
            "ejecutar el borrado real."
        )
        return

    backup_path: Path | None = None
    if not args.skip_backup:
        backup_path = _hacer_backup(db_path)
        log.info("backup_creado", destino=str(backup_path))
        print(f"\nBackup creado: {backup_path}")
    else:
        log.warning("reset_sin_backup", db_path=str(db_path))

    con = sqlite3.connect(db_path)
    try:
        for tabla in TABLAS_EN_ORDEN:
            con.execute(f"DELETE FROM {tabla}")
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    con = sqlite3.connect(db_path)
    despues = _contar_filas(con)
    con.close()

    log.info(
        "reset_completado", db_path=str(db_path), backup=str(backup_path) if backup_path else None
    )
    print("\nFilas después del borrado:")
    for tabla, n in despues.items():
        print(f"  {tabla}: {n}")
    print("\nListo. Las tablas legadas de Control Desidia no se tocaron.")


if __name__ == "__main__":
    main()
