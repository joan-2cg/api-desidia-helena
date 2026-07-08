from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.exceptions import DesidiaAPIError


def desidia_error_response(exc: DesidiaAPIError) -> JSONResponse:
    """Envelope JSON estándar de error. Reutilizado por `ClientHeaderMiddleware`,
    que no puede depender de `@app.exception_handler` — Starlette no enruta
    ahí las excepciones lanzadas dentro de un `BaseHTTPMiddleware`."""
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {
                "codigo": exc.codigo,
                "detalle": exc.detalle or str(exc),
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DesidiaAPIError)
    async def _handle_desidia(_request: Request, exc: DesidiaAPIError) -> JSONResponse:
        return desidia_error_response(exc)
