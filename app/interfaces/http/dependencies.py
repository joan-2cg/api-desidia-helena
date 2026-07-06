"""FastAPI dependencies — punto de intercambio Fake ↔ Real.

**Este archivo es el ÚNICO lugar que hay que tocar cuando Erik entregue los
servicios reales** (Día 4). Ver app/infrastructure/CLAUDE.md.

Cambio: en .env poner HELENA_GATEWAY_MODE=real. Nada más se toca.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.get_expediente import GetExpediente
from app.application.use_cases.sync_sabana import SyncSabana
from app.config import Settings, get_settings
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.infrastructure.helena.fake_gateway import FakeHelenaGateway
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.repositories.proceso_repository import (
    SqliteProcesoRepository,
)


def get_helena_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HelenaGatewayPort:
    """Selecciona Fake o Real según settings.helena_gateway_mode.

    Ver ADR 0003 (Basic Auth) y app/infrastructure/helena/CLAUDE.md.
    """
    if settings.helena_gateway_mode == "fake":
        return FakeHelenaGateway()

    # Modo real: lazy import para no cargar httpx/keyring innecesariamente.
    import keyring  # noqa: PLC0415

    from app.infrastructure.helena.http_gateway import HelenaHttpGateway  # noqa: PLC0415

    user = keyring.get_password(settings.keyring_service, "username") or ""
    pwd = keyring.get_password(settings.keyring_service, user) or ""
    if not user or not pwd:
        raise RuntimeError(
            f"Credenciales no encontradas en keyring '{settings.keyring_service}'. "
            "Corre scripts/setup_credentials.py."
        )
    return HelenaHttpGateway(
        base_url=settings.helena_base_url,
        usuario=user,
        password=pwd,
        timeout_s=settings.helena_timeout_s,
    )


def get_proceso_repo(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SqliteProcesoRepository:
    return SqliteProcesoRepository(session=session)


def get_use_case_expediente(
    helena: Annotated[HelenaGatewayPort, Depends(get_helena_gateway)],
    repo: Annotated[SqliteProcesoRepository, Depends(get_proceso_repo)],
) -> GetExpediente:
    return GetExpediente(helena=helena, proceso_repo=repo)


def get_use_case_sync(
    helena: Annotated[HelenaGatewayPort, Depends(get_helena_gateway)],
    repo: Annotated[SqliteProcesoRepository, Depends(get_proceso_repo)],
) -> SyncSabana:
    return SyncSabana(helena=helena, proceso_repo=repo)
