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


class SyncJobNoEncontrado(DesidiaAPIError):
    """job_id no existe. Ver GET /api/v1/sync/status/{job_id}."""

    codigo = "SYNC_JOB_NO_ENCONTRADO"
    http_status = 404


class SesionNoIniciada(DesidiaAPIError):
    """No hay credenciales de Helena en el caché de sesión (ADR-0006).

    Desidia debe mostrar la pantalla de login y llamar
    POST /api/v1/auth/login antes de reintentar.
    """

    codigo = "SESION_NO_INICIADA"
    http_status = 401


class ClienteNoAutorizado(DesidiaAPIError):
    """Falta el header `X-Desidia-Client` o no coincide con el esperado (D-05).

    Bind a 127.0.0.1 evita superficie externa, pero cualquier proceso local
    podría llamar la API — este header confirma que el caller es Desidia.
    """

    codigo = "CLIENTE_NO_AUTORIZADO"
    http_status = 403
