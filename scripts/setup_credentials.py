"""Guarda credenciales técnicas de Helena en keyring del SO.

Ver ADR 0003 (Basic Auth) y docs/runbook.md.

Uso:
    python scripts/setup_credentials.py

Pide usuario y contraseña por consola y los almacena bajo el servicio
Helena.API.Medellin. Se recuperan luego desde
app/interfaces/http/dependencies.py:get_helena_gateway.
"""
from __future__ import annotations

import getpass

import keyring

from app.config import get_settings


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
