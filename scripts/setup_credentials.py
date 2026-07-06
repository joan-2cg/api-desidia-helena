"""Guarda credenciales técnicas de Helena en keyring del SO.

Ver ADR 0003 (Basic Auth) y docs/runbook.md.

Uso (requiere el entorno virtual activado — `.\\.venv\\Scripts\\Activate.ps1`):
    python scripts/setup_credentials.py

Pide usuario y contraseña por consola y los almacena bajo el servicio
Helena.API.Medellin. Se recuperan luego desde
app/interfaces/http/dependencies.py:get_helena_gateway.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ancla la ejecución a la raíz del proyecto (ver migrate_legacy_data.py para
# el detalle) — así `get_settings()` encuentra el `.env` sin importar desde
# qué carpeta se invoque este script.
os.chdir(Path(__file__).resolve().parent.parent)

try:
    import getpass

    import keyring

    from app.config import get_settings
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


def main() -> None:
    settings = get_settings()
    print(f"Servicio: {settings.keyring_service}")
    user = input("Usuario técnico Helena: ").strip()
    pwd = getpass.getpass("Contraseña: ")
    keyring.set_password(settings.keyring_service, "username", user)
    keyring.set_password(settings.keyring_service, user, pwd)
    print("Credenciales guardadas correctamente.")


if __name__ == "__main__":
    main()
