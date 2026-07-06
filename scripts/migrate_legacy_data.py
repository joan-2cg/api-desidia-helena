"""Traspasa datos de la BD legada (Desidia) a la BD reestructurada.

⚠️  Trabajar SIEMPRE sobre una COPIA de la BD legada (R-06). Este script abre
el archivo fuente en modo SOLO LECTURA (`mode=ro`) como salvaguarda adicional
— nunca escribe en `gestion_juridica.db`, solo lee.

Ver docs/reference/Diseno_API_Integracion_Helena_Desidia.md §9.4 y
app/infrastructure/persistence/CLAUDE.md §"Migración de datos legacy".
La lógica de cada etapa vive en `scripts/migrate_legacy/` (un archivo por
etapa); este archivo solo orquesta.

Uso (requiere el entorno virtual activado — `.\\.venv\\Scripts\\Activate.ps1`):
    python scripts/migrate_legacy_data.py
    python scripts/migrate_legacy_data.py --source ruta\\a\\copia.db --dry-run
    python scripts/migrate_legacy_data.py --limit 100          # prueba rápida
    python scripts/migrate_legacy_data.py --chunk-size 1000

Decisiones de mapeo tomadas al inspeccionar los datos reales — ver el
docstring de cada módulo en `scripts/migrate_legacy/` para el detalle
(RN-04 y el vocabulario real de Estado en `procesos.py`; P-01/P-02 y la
cédula del abogado en `abogados.py`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ancla la ejecución a la raíz del proyecto sin importar desde qué carpeta
# se invoque el script (ej. `cd scripts && python migrate_legacy_data.py`).
# Sin esto: (a) `import scripts.migrate_legacy...` falla porque Python solo
# agrega la carpeta del script al sys.path, no la raíz; (b) `--source` y el
# `.env`/`data/api_desidia.db` por defecto se resolverían relativos a la
# carpeta equivocada.
_RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(_RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PROYECTO))
os.chdir(_RAIZ_PROYECTO)

try:
    import argparse

    from sqlalchemy import create_engine

    from app.config import get_settings
    from app.shared.logging import configure_logging, get_logger
    from scripts.migrate_legacy.abogados import migrar_abogados
    from scripts.migrate_legacy.asignaciones import migrar_asignaciones
    from scripts.migrate_legacy.db import abrir_legacy
    from scripts.migrate_legacy.documentos import migrar_documentos
    from scripts.migrate_legacy.procesos import construir_mapa_asignacion_activa, migrar_procesos
except ModuleNotFoundError as exc:
    print(
        f"[ERROR] Falta el módulo '{exc.name}'.\n"
        "¿Activaste el entorno virtual? En PowerShell:\n"
        "  .\\.venv\\Scripts\\Activate.ps1\n"
        "Si no existe todavía, créalo primero:\n"
        "  py -3.13 -m venv .venv\n"
        "  .\\.venv\\Scripts\\Activate.ps1\n"
        '  pip install -e ".[dev]"',
        file=sys.stderr,
    )
    raise SystemExit(1) from exc

log = get_logger(__name__)
CHUNK_SIZE_DEFAULT = 500


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("gestion_juridica.db"),
        help="Ruta a la copia de la BD legada (nunca el original, R-06).",
    )
    parser.add_argument("--chunk-size", type=int, default=CHUNK_SIZE_DEFAULT)
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Límite de procesos a migrar (para pruebas rápidas).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Ejecuta todo pero revierte cada transacción (no persiste nada).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    configure_logging(get_settings().log_level)

    if not args.source.exists():
        raise SystemExit(f"No existe el archivo fuente: {args.source}")

    log.info("migracion_iniciada", source=str(args.source), dry_run=args.dry_run)
    legacy = abrir_legacy(args.source)
    engine = create_engine(get_settings().db_url_sync, echo=False)

    try:
        reporte_abogados, cedulas_validas = migrar_abogados(
            legacy, engine, args.chunk_size, args.dry_run
        )
        mapa_activa = construir_mapa_asignacion_activa(legacy, cedulas_validas)
        reporte_procesos, procesos_migrados = migrar_procesos(
            legacy, engine, args.chunk_size, args.dry_run, mapa_activa, args.limit
        )
        reporte_asignaciones = migrar_asignaciones(
            legacy, engine, args.chunk_size, args.dry_run, cedulas_validas, procesos_migrados
        )
        reporte_documentos = migrar_documentos(
            legacy, engine, args.chunk_size, args.dry_run, procesos_migrados
        )
    finally:
        legacy.close()
        engine.dispose()

    print("\n" + "=" * 70)
    print("REPORTE FINAL DE MIGRACIÓN" + (" (DRY RUN — nada se persistió)" if args.dry_run else ""))
    print("=" * 70)
    for reporte in (reporte_abogados, reporte_procesos, reporte_asignaciones, reporte_documentos):
        reporte.imprimir()


if __name__ == "__main__":
    main()
