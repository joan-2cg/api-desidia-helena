from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from http import HTTPStatus

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.config import get_settings
from app.domain.exceptions import ClienteNoAutorizado
from app.infrastructure.persistence.database import get_session_factory
from app.infrastructure.persistence.models import AuditLogModel
from app.interfaces.http.errors import desidia_error_response
from app.shared.logging import get_logger

_PREFIJO_AUDITADO = "/api/v1/"
_log = get_logger(__name__)


class ClientHeaderMiddleware(BaseHTTPMiddleware):
    """Exige el header `X-Desidia-Client` en todo `/api/v1/*` (D-05).

    Bind a 127.0.0.1 evita superficie externa, pero cualquier proceso local
    podría llamar la API — este header confirma que el caller es Desidia.
    `/health` queda fuera (sin prefijo `/api/v1/`), sigue siendo el semáforo
    simple sin fricción.

    Construye el JSON de error directamente en vez de solo `raise` — Starlette
    no enruta las excepciones lanzadas dentro de un `BaseHTTPMiddleware` hacia
    los handlers de `@app.exception_handler` (limitación conocida).
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not request.url.path.startswith(_PREFIJO_AUDITADO):
            return await call_next(request)

        settings = get_settings()
        if request.headers.get("X-Desidia-Client") != settings.allowed_client:
            return desidia_error_response(
                ClienteNoAutorizado("Header X-Desidia-Client ausente o inválido")
            )

        return await call_next(request)


class AuditLogMiddleware(BaseHTTPMiddleware):
    """Escribe una fila en `audit_log` por cada request auditable.

    No lanza si falla la escritura de auditoría — un problema de trazabilidad
    no debe tumbar la respuesta al cliente (se registra en logs de proceso).
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not request.url.path.startswith(_PREFIJO_AUDITADO):
            return await call_next(request)

        cedula_consultada = await _extraer_cedula(request)
        inicio = time.perf_counter()
        resultado = "ok"
        try:
            response = await call_next(request)
            if response.status_code >= HTTPStatus.BAD_REQUEST:
                resultado = "error"
            return response
        except Exception:
            resultado = "error"
            raise
        finally:
            latencia_ms = int((time.perf_counter() - inicio) * 1000)
            await _registrar_auditoria(
                request=request,
                resultado=resultado,
                latencia_ms=latencia_ms,
                cedula_consultada=cedula_consultada,
            )


async def _extraer_cedula(request: Request) -> str | None:
    """Lee `cedula_abogado` del body JSON sin romper la lectura posterior.

    Starlette cachea `request.body()` — el endpoint downstream puede leerlo
    de nuevo sin problema (no se consume el stream ASGI dos veces).
    """
    if request.method != "POST" or "application/json" not in request.headers.get(
        "content-type", ""
    ):
        return None
    try:
        cuerpo = await request.body()
        data = json.loads(cuerpo) if cuerpo else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    valor = data.get("cedula_abogado") if isinstance(data, dict) else None
    return str(valor) if valor else None


async def _registrar_auditoria(
    request: Request,
    resultado: str,
    latencia_ms: int,
    cedula_consultada: str | None,
) -> None:
    numero_proceso = request.path_params.get("numero_proceso")
    try:
        factory = get_session_factory()
        async with factory() as session:
            session.add(
                AuditLogModel(
                    timestamp=datetime.now(UTC),
                    endpoint=f"{request.method} {request.url.path}",
                    usuario_local=request.headers.get("X-Desidia-Client"),
                    numero_proceso_consultado=numero_proceso,
                    cedula_consultada=cedula_consultada,
                    resultado=resultado,
                    latencia_ms=latencia_ms,
                )
            )
            await session.commit()
    except Exception:
        # La auditoría nunca debe tumbar la respuesta al cliente.
        _log.exception("audit_log_write_failed", endpoint=request.url.path)
