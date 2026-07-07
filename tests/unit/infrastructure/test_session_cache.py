"""SessionCache — caché de credenciales UME en memoria (ADR-0006)."""

from __future__ import annotations

from app.infrastructure.auth.session_cache import SessionCache


def test_cache_nuevo_no_esta_autenticado() -> None:
    cache = SessionCache()

    assert cache.is_authenticated() is False
    assert cache.get() is None


def test_set_guarda_credenciales_y_marca_autenticado() -> None:
    cache = SessionCache()

    cache.set(usuario="jcardenas", password="secreta")

    assert cache.is_authenticated() is True
    credenciales = cache.get()
    assert credenciales is not None
    assert credenciales.usuario == "jcardenas"
    assert credenciales.password == "secreta"


def test_clear_borra_credenciales() -> None:
    cache = SessionCache()
    cache.set(usuario="jcardenas", password="secreta")

    cache.clear()

    assert cache.is_authenticated() is False
    assert cache.get() is None


def test_set_repetido_sobrescribe_credenciales_previas() -> None:
    cache = SessionCache()
    cache.set(usuario="usuario_a", password="clave_a")

    cache.set(usuario="usuario_b", password="clave_b")

    credenciales = cache.get()
    assert credenciales is not None
    assert credenciales.usuario == "usuario_b"
    assert credenciales.password == "clave_b"
