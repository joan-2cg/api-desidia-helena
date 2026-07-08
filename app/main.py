from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.interfaces.http.errors import register_exception_handlers
from app.interfaces.http.middleware import AuditLogMiddleware, ClientHeaderMiddleware
from app.interfaces.http.routers import auth, expediente, health, sabana, sync_status
from app.shared.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ciclo de vida de la app: startup + shutdown."""
    settings = get_settings()
    configure_logging(settings.log_level)
    log = get_logger("app.main")
    log.info(
        "api_startup",
        helena_base_url=settings.helena_base_url,
        db_url=settings.db_url,
    )
    yield
    log.info("api_shutdown")


app = FastAPI(
    title="API Integración Desidia ↔ Helena",
    version="0.1.0",
    description=(
        "Anti-Corruption Layer entre Helena (SAP NetWeaver) y Control Desidia. "
        "Consume los dos servicios REST de Helena y los expone en formato "
        "consumible por Desidia. Persiste en SQLite reestructurado. "
        "Ver docs/reference/Diseno_API_Integracion_Helena_Desidia.md para detalle."
    ),
    lifespan=lifespan,
)

register_exception_handlers(app)
# Orden importa: el último agregado queda más "afuera" (Starlette). Con este
# orden, AuditLogMiddleware envuelve a ClientHeaderMiddleware — así los
# intentos rechazados por header inválido también quedan auditados (RNF-10).
app.add_middleware(ClientHeaderMiddleware)
app.add_middleware(AuditLogMiddleware)

# Routers montados. Health en raíz para simplicidad del semáforo de Desidia.
app.include_router(health.router, tags=["meta"])
app.include_router(auth.router, prefix="/api/v1", tags=["auth"])
app.include_router(expediente.router, prefix="/api/v1", tags=["expediente"])
app.include_router(sabana.router, prefix="/api/v1", tags=["sabana"])
app.include_router(sync_status.router, prefix="/api/v1", tags=["sync"])
