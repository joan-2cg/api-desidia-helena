"""Fixtures compartidas. Ver tests/CLAUDE.md.

ADR-0007: ya no existe modo fake — `HelenaHttpGateway` (real) es la única
implementación de `HelenaGatewayPort`. Los tests marcados `@pytest.mark.real`
ejercitan el ambiente test real de Helena y necesitan credenciales en
`keyring` (mismo mecanismo que usa la app, ver `scripts/setup_credentials.py`).
Si no hay credenciales, se saltan con mensaje claro — nunca fallan de forma
confusa ni usan datos inventados como sustituto.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import keyring
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.models import Base
from app.main import app


@pytest.fixture(scope="session")
def event_loop():
    """Un solo event loop por sesión de tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def in_memory_session() -> AsyncIterator[AsyncSession]:
    """Sesión SQLAlchemy en memoria, aislada por test."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
def client(in_memory_session: AsyncSession) -> AsyncIterator[TestClient]:
    """TestClient con `X-Desidia-Client` ya puesto (D-05, `ClientHeaderMiddleware`)
    y `get_session` sobreescrito hacia una BD SQLite en memoria aislada por
    test, con el schema ya aplicado.

    Sin esto, la app usaba su `get_session` real (lee `DB_PATH` de `.env`) —
    localmente eso "funcionaba" solo porque `.env` apuntaba a una base real
    ya migrada, pero en CI (checkout limpio, sin `.env`, sin ninguna BD
    creada) fallaba con `no such table: procesos` en cualquier test que
    tocara la BD. Ver tests/CLAUDE.md: nunca la BD real de
    desarrollo/producción, siempre in-memory o fixture temporal.

    Todo test e2e que llame `/api/v1/*` debe usar este fixture en vez de
    `TestClient(app)` directo, o el middleware lo rechaza con 403. Para
    sembrar datos previos a la llamada HTTP, usa el fixture
    `in_memory_session` directamente — es la misma sesión que ve la API.
    """

    async def _get_session_override() -> AsyncIterator[AsyncSession]:
        yield in_memory_session

    app.dependency_overrides[get_session] = _get_session_override
    settings = get_settings()
    yield TestClient(app, headers={"X-Desidia-Client": settings.allowed_client})
    app.dependency_overrides.pop(get_session, None)


@pytest.fixture
def helena_credenciales_reales() -> tuple[str, str]:
    """Credenciales reales desde keyring, para tests `@pytest.mark.real`.

    Salta el test (no lo falla) si no hay credenciales configuradas —
    permite que quien no las tenga corra el resto de la suite sin fricción.
    """
    settings = get_settings()
    usuario = keyring.get_password(settings.keyring_service, "username") or ""
    password = keyring.get_password(settings.keyring_service, usuario) or ""
    if not usuario or not password:
        pytest.skip(
            "Sin credenciales en keyring — corre "
            "'python scripts/setup_credentials.py' para habilitar tests @real."
        )
    return usuario, password
