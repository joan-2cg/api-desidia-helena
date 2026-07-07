from __future__ import annotations

from typing import Annotated

import keyring
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.get_expediente import GetExpediente
from app.application.use_cases.get_sync_status import GetSyncStatus
from app.application.use_cases.sync_sabana import SyncSabana
from app.config import Settings, get_settings
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.infrastructure.helena.http_gateway import HelenaHttpGateway
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.repositories.proceso_repository import (
    SqliteProcesoRepository,
)
from app.infrastructure.persistence.repositories.sync_job_repository import (
    SqliteSyncJobRepository,
)


def get_helena_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HelenaGatewayPort:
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


def get_sync_job_repo(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SqliteSyncJobRepository:
    return SqliteSyncJobRepository(session=session)


def get_use_case_expediente(
    repo: Annotated[SqliteProcesoRepository, Depends(get_proceso_repo)],
) -> GetExpediente:
    """RF-01 se sirve siempre desde la BD local — Helena no expone consulta
    por id_proceso (ver app/infrastructure/helena/CLAUDE.md)."""
    return GetExpediente(proceso_repo=repo)


def get_use_case_sync(
    helena: Annotated[HelenaGatewayPort, Depends(get_helena_gateway)],
    repo: Annotated[SqliteProcesoRepository, Depends(get_proceso_repo)],
    sync_job_repo: Annotated[SqliteSyncJobRepository, Depends(get_sync_job_repo)],
) -> SyncSabana:
    return SyncSabana(helena=helena, proceso_repo=repo, sync_job_repo=sync_job_repo)


def get_use_case_sync_status(
    sync_job_repo: Annotated[SqliteSyncJobRepository, Depends(get_sync_job_repo)],
) -> GetSyncStatus:
    return GetSyncStatus(sync_job_repo=sync_job_repo)
