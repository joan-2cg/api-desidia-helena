"""POST /api/v1/auth/login, /logout, GET /status. ADR-0006, CLAUDE.md §11.

Valida las credenciales contra Helena real antes de cachear la sesión (ver
`app/application/use_cases/login_helena.py`) — Helena no tiene un endpoint
dedicado para esto, pero cualquier llamada real ya rechaza Basic Auth
inválido con 401/403. Sin esto, cualquier usuario/contraseña quedaba
"autenticado" sin verificación real (hallazgo 2026-07-07).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.use_cases.login_helena import LoginHelena
from app.infrastructure.auth.session_cache import SessionCache, get_session_cache
from app.infrastructure.helena.http_gateway import HelenaHttpGateway
from app.interfaces.http.dependencies import get_helena_login_gateway_factory
from app.interfaces.http.schemas.auth import (
    LoginRequest,
    LoginResponse,
    SessionStatusResponse,
)

router = APIRouter()


@router.post(
    "/auth/login",
    response_model=LoginResponse,
    summary="Valida credenciales UME contra Helena y las guarda en el caché de sesión (ADR-0006)",
)
async def login(
    body: LoginRequest,
    cache: Annotated[SessionCache, Depends(get_session_cache)],
    gateway_factory: Annotated[
        Callable[[str, str], HelenaHttpGateway], Depends(get_helena_login_gateway_factory)
    ],
) -> LoginResponse:
    gateway = gateway_factory(body.usuario, body.password)
    try:
        await LoginHelena(helena=gateway).execute(body.usuario)
    finally:
        await gateway.close()

    cache.set(usuario=body.usuario, password=body.password)
    return LoginResponse(status="ok", usuario=body.usuario)


@router.post(
    "/auth/logout",
    status_code=204,
    summary="Borra el caché de sesión (cierre explícito de Desidia)",
)
async def logout(cache: Annotated[SessionCache, Depends(get_session_cache)]) -> None:
    cache.clear()


@router.get(
    "/auth/status",
    response_model=SessionStatusResponse,
    summary="Consulta si hay una sesión activa en el caché de memoria",
)
async def status(
    cache: Annotated[SessionCache, Depends(get_session_cache)],
) -> SessionStatusResponse:
    credenciales = cache.get()
    if credenciales is None:
        return SessionStatusResponse(autenticado=False)
    return SessionStatusResponse(autenticado=True, usuario=credenciales.usuario)
