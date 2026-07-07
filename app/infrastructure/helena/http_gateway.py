"""HelenaHttpGateway — implementación real contra los 2 servicios REST de Erik.

Contrato real confirmado el 6 jul 2026. Ver app/infrastructure/helena/CLAUDE.md.
Referencias:
  - ADR 0001 (ACL)
  - ADR 0003 (Basic Auth por request)
  - ADR 0006 (credenciales de sesión en memoria, no keyring)
  - RNF-01, RNF-02, RNF-03 (seguridad)
"""

from __future__ import annotations

import base64
from http import HTTPStatus

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso
from app.domain.exceptions import HelenaAuthError, HelenaTimeout, HelenaUnavailable
from app.infrastructure.helena.schemas import raw_to_documentos_map, raw_to_procesos


class HelenaHttpGateway:
    """Cliente HTTP hacia Helena. Basic Auth por request (ADR 0003, ADR 0006)."""

    def __init__(
        self,
        base_url: str,
        usuario: str,
        password: str,
        timeout_s: float = 60.0,
    ) -> None:
        token = base64.b64encode(f"{usuario}:{password}".encode()).decode()
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout_s,
            headers={"Authorization": f"Basic {token}"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def obtener_procesos(self, cedula_abogado: str) -> list[Proceso]:
        resp = await self._get_with_retry(
            "/api/helena/desidia/procesos", params={"docabogado": cedula_abogado}
        )
        self._verificar_status(resp)
        return raw_to_procesos(resp.json())

    async def obtener_documentos(self, cedula_abogado: str) -> dict[int, tuple[Documento, ...]]:
        resp = await self._get_with_retry(
            "/api/helena/desidia/documentos/files", params={"docabogado": cedula_abogado}
        )
        self._verificar_status(resp)
        return raw_to_documentos_map(resp.json())

    @staticmethod
    def _verificar_status(resp: httpx.Response) -> None:
        if resp.status_code in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            raise HelenaAuthError(f"Auth error HTTP {resp.status_code}")
        if resp.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise HelenaUnavailable(f"HTTP {resp.status_code}")

    async def _get_with_retry(self, path: str, params: dict[str, str]) -> httpx.Response:
        """RNF-10: retry con backoff exponencial en errores transitorios.

        NO reintenta 401/403 (RN de app/infrastructure/helena/CLAUDE.md).
        """
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=8),
                retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
                reraise=True,
            ):
                with attempt:
                    resp = await self._client.get(path, params=params)
                    if resp.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
                        raise httpx.HTTPError(f"HTTP {resp.status_code}")
                    return resp
        except httpx.TimeoutException as e:
            raise HelenaTimeout(f"Timeout consultando {path}") from e
        except httpx.HTTPError as e:
            raise HelenaUnavailable(str(e)) from e
        raise RuntimeError("Unreachable")
