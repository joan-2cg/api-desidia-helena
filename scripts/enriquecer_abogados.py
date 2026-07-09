from __future__ import annotations

import os
import sys
from pathlib import Path

_RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(_RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(_RAIZ_PROYECTO))
os.chdir(_RAIZ_PROYECTO)

try:
    import argparse

    from sqlalchemy import create_engine

    from app.config import get_settings
    from app.shared.logging import configure_logging, get_logger
    from scripts.migrate_legacy.db import abrir_legacy
    from scripts.migrate_legacy.enriquecer_abogados import enriquecer_abogados
except ModuleNotFoundError as exc:
    print(
        f"[ERROR] Falta el módulo '{exc.name}'.\n"
        "¿Activaste el entorno virtual? En PowerShell:\n"
        "  .\\.venv\\Scripts\\Activate.ps1",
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

    log.info("enriquecimiento_iniciado", source=str(args.source), dry_run=args.dry_run)
    legacy = abrir_legacy(args.source)
    engine = create_engine(get_settings().db_url_sync, echo=False)

    try:
        reporte = enriquecer_abogados(legacy, engine, args.chunk_size, args.dry_run)
    finally:
        legacy.close()
        engine.dispose()

    print("\n" + "=" * 70)
    print("REPORTE DE ENRIQUECIMIENTO" + (" (DRY RUN — nada se persistió)" if args.dry_run else ""))
    print("=" * 70)
    reporte.imprimir()


if __name__ == "__main__":
    main()
