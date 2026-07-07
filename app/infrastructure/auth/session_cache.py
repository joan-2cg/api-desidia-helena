from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Credenciales:
    """Credenciales de red (UME) del usuario final activo en Desidia."""

    usuario: str
    password: str


class SessionCache:
    """Caché en memoria, sin persistencia. Ver ADR-0006."""

    def __init__(self) -> None:
        self._credenciales: Credenciales | None = None

    def set(self, usuario: str, password: str) -> None:
        self._credenciales = Credenciales(usuario=usuario, password=password)

    def get(self) -> Credenciales | None:
        return self._credenciales

    def clear(self) -> None:
        self._credenciales = None

    def is_authenticated(self) -> bool:
        return self._credenciales is not None


_session_cache = SessionCache()


def get_session_cache() -> SessionCache:
    """Punto único de acceso al singleton — permite override limpio en tests."""
    return _session_cache
