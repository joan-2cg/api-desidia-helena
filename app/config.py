"""Configuración global de la aplicación.

Cargada desde variables de entorno o archivo .env (via pydantic-settings).
Se inyecta por Depends() en los routers.

Ver `CLAUDE.md` raíz §5 (decisiones firmes) y §20 (comandos).
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración global. Se instancia una vez (singleton) y se inyecta."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Helena --------------------------------------------------------------
    # Ver D-04 (Basic Auth) y ADR 0003.
    # P-03 pendiente: URL exacta la confirma Erik.
    helena_base_url: str = Field(default="https://www.medellin.gov.co/helena-api")
    helena_timeout_s: float = Field(default=60.0)
    keyring_service: str = Field(default="Helena.API.Medellin")
    helena_gateway_mode: Literal["fake", "real"] = Field(default="fake")

    # --- BD ------------------------------------------------------------------
    # Ver D-02 y ADR 0002. Si vacío, usa data/api_desidia.db en dev.
    db_path: str = Field(default="")

    # --- Servidor ------------------------------------------------------------
    # Ver D-05: la API escucha solo en 127.0.0.1. Header X-Desidia-Client
    # obligatorio para trazabilidad (RNF-10).
    allowed_client: str = Field(default="control-desidia")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO")

    # --- Derivados -----------------------------------------------------------
    @property
    def db_url(self) -> str:
        """URL async de SQLAlchemy. Ver ADR 0002."""
        if self.db_path:
            return f"sqlite+aiosqlite:///{self.db_path}"
        default = Path("data") / "api_desidia.db"
        return f"sqlite+aiosqlite:///{default.as_posix()}"

    @property
    def db_url_sync(self) -> str:
        """URL sync para Alembic (que no maneja async nativamente)."""
        return self.db_url.replace("sqlite+aiosqlite://", "sqlite://")


_settings: Settings | None = None


def get_settings() -> Settings:
    """Singleton. Se sobreescribe en tests con dependency_overrides."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
