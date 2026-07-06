"""Excepciones tipadas del dominio.

Ver app/interfaces/CLAUDE.md tabla "Manejo de errores (mapping HTTP)".
Se traducen a JSON en app/interfaces/http/errors.py:

    { "error": { "codigo": "CODIGO", "detalle": "mensaje humano" } }
"""

from __future__ import annotations


class DesidiaAPIError(Exception):
    """Base para todas las excepciones tipadas del dominio."""

    codigo: str = "ERROR_INTERNO"
    http_status: int = 500

    def __init__(self, detalle: str = "") -> None:
        self.detalle = detalle
        super().__init__(detalle)


class ProcesoNoEncontrado(DesidiaAPIError):
    codigo = "PROCESO_NO_ENCONTRADO"
    http_status = 404


class NumeroProcesoInvalido(DesidiaAPIError):
    codigo = "NUMERO_PROCESO_INVALIDO"
    http_status = 422


class CedulaInvalida(DesidiaAPIError):
    codigo = "CEDULA_INVALIDA"
    http_status = 422


class RangoFechasInvertido(DesidiaAPIError):
    codigo = "RANGO_FECHAS_INVERTIDO"
    http_status = 422


class HelenaUnavailable(DesidiaAPIError):
    """Helena respondió 5xx o hubo error de red."""

    codigo = "HELENA_UNAVAILABLE"
    http_status = 502


class HelenaTimeout(DesidiaAPIError):
    """Timeout en llamada a Helena. HELENA_TIMEOUT_S en .env."""

    codigo = "HELENA_TIMEOUT"
    http_status = 504


class HelenaAuthError(DesidiaAPIError):
    """Helena respondió 401/403. No reintentar; forzar reauth."""

    codigo = "HELENA_AUTH_ERROR"
    http_status = 502


class SyncYaEnCurso(DesidiaAPIError):
    """Sync duplicado para la misma cédula."""

    codigo = "SYNC_YA_EN_CURSO"
    http_status = 409
