"""Schemas Pydantic para /api/v1/auth (login, logout, status). ADR-0006."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Credenciales de red (UME) capturadas por la pantalla de login de Desidia."""

    usuario: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    status: str
    usuario: str


class SessionStatusResponse(BaseModel):
    autenticado: bool
    usuario: str | None = None
