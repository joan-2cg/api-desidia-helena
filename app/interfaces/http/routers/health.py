"""GET /health — semáforo verde/rojo para Desidia. CLAUDE.md §9."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings

router = APIRouter()


@router.get("/health", summary="Estado de la API")
async def health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, str]:
    return {
        "status": "ok",
        "version": "0.1.0",
        "gateway_mode": settings.helena_gateway_mode,
    }
