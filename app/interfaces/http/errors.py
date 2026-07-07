from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.exceptions import DesidiaAPIError


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DesidiaAPIError)
    async def _handle_desidia(_request: Request, exc: DesidiaAPIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": {
                    "codigo": exc.codigo,
                    "detalle": exc.detalle or str(exc),
                }
            },
        )
