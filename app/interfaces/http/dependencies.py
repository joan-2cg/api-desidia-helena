from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.get_expediente import GetExpediente
from app.application.use_cases.get_sync_status import GetSyncStatus
from app.application.use_cases.listar_procesos import ListarProcesos
from app.application.use_cases.sync_sabana import SyncSabana
from app.config import Settings, get_settings
from app.domain.exceptions import SesionNoIniciada
from app.domain.ports.helena_gateway import HelenaGatewayPort
from app.infrastructure.auth.session_cache import SessionCache, get_session_cache
from app.infrastructure.helena.http_gateway import HelenaHttpGateway
from app.infrastructure.persistence.database import get_session
from app.infrastructure.persistence.repositories.proceso_repository import (
    SqliteProcesoRepository,
)
from app.infrastructure.persistence.repositories.sync_job_repository import (
    SqliteSyncJobRepository,
)

x_desidia_client_scheme = APIKeyHeader(
    name="X-Desidia-Client",
    auto_error=False,
    description=(
        "Identifica a Control Desidia como cliente autorizado (D-05). "
        "El valor real se valida en ClientHeaderMiddleware, no aquí — esta "
        "dependencia solo existe para que Swagger UI muestre el campo y el "
        "botón 'Authorize', ya que un middleware no aparece en el schema "
        "OpenAPI por defecto."
    ),
)
"""Declarado como Security scheme puramente para documentación (Swagger UI).

`auto_error=False` porque la validación real y el 403 siguen viviendo en
`ClientHeaderMiddleware` — una sola fuente de verdad para el rechazo, esto
solo hace que el header sea *visible* como parámetro en /docs.
"""


def get_helena_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
    cache: Annotated[SessionCache, Depends(get_session_cache)],
) -> HelenaGatewayPort:
    """Construye el gateway con las credenciales UME del caché de sesión.

    ADR-0006: las credenciales ya no viven en `keyring` (eran de usuario
    final, no de servicio). Sin login previo (`POST /api/v1/auth/login`),
    no hay sesión y se levanta `SesionNoIniciada` (401).
    """
    credenciales = cache.get()
    if credenciales is None:
        raise SesionNoIniciada("No hay sesión activa. Inicia sesión con POST /api/v1/auth/login.")
    return HelenaHttpGateway(
        base_url=settings.helena_base_url,
        usuario=credenciales.usuario,
        password=credenciales.password,
        timeout_s=settings.helena_timeout_s,
    )


def get_helena_login_gateway_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[[str, str], HelenaHttpGateway]:
    """Factory para construir un gateway con credenciales recién ingresadas
    en el login — distinto de `get_helena_gateway`, que lee del caché de
    sesión ya establecido (todavía no existe sesión durante el login).
    Inyectable/reemplazable en tests para no depender de red real."""

    def _factory(usuario: str, password: str) -> HelenaHttpGateway:
        return HelenaHttpGateway(
            base_url=settings.helena_base_url,
            usuario=usuario,
            password=password,
            timeout_s=settings.helena_timeout_s,
        )

    return _factory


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


def get_use_case_listar_procesos(
    repo: Annotated[SqliteProcesoRepository, Depends(get_proceso_repo)],
) -> ListarProcesos:
    """RF-05: sábana plana completa, sin llamar a Helena."""
    return ListarProcesos(proceso_repo=repo)
