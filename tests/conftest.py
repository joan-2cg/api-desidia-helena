"""Fixtures compartidas. Ver tests/CLAUDE.md."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.infrastructure.persistence.models import Base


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


@pytest.fixture(autouse=True)
def _use_fake_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fuerza modo fake en todos los tests. Nunca red real."""
    monkeypatch.setenv("HELENA_GATEWAY_MODE", "fake")
    os.environ["HELENA_GATEWAY_MODE"] = "fake"
