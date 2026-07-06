"""HelenaHttpGateway — implementación real contra servicios REST de Erik.

⚠️  STUB. Se completa cuando Erik entregue el contrato real (Día 4).
Hasta entonces se usa FakeHelenaGateway.

Ver app/infrastructure/helena/CLAUDE.md.
Referencias:
  - ADR 0001 (ACL)
  - ADR 0003 (Basic Auth por request)
  - RNF-01, RNF-02, RNF-03 (seguridad)
  - P-03, P-04 (preguntas abiertas: URL exacta + formato de fechas)
"""

from __future__ import annotations

import base64
from datetime import date
from http import HTTPStatus

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.domain.entities.proceso import Proceso
from app.domain.exceptions import HelenaAuthError, HelenaTimeout, HelenaUnavailable


class HelenaHttpGateway:
    """Cliente HTTP hacia Helena. Basic Auth por request (ADR 0003)."""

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

    async def obtener_expediente(self, numero_proceso: str) -> Proceso | None:
        try:
            resp = await self._get_with_retry(f"/expediente/{numero_proceso}")
        except httpx.TimeoutException as e:
            raise HelenaTimeout(f"Timeout consultando expediente {numero_proceso}") from e
        except httpx.HTTPError as e:
            raise HelenaUnavailable(str(e)) from e

        if resp.status_code == HTTPStatus.NOT_FOUND:
            return None
        if resp.status_code in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            raise HelenaAuthError(f"Auth error HTTP {resp.status_code}")
        if resp.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise HelenaUnavailable(f"HTTP {resp.status_code}")

        # TODO(P-03, P-04): mapear resp.json() usando helena/schemas.py
        # cuando Erik confirme estructura y formato de fechas.
        raise NotImplementedError(
            "Pendiente adapter con el contrato real de Erik (Día 4 del roadmap). "
            "Ver docs/reference/Diseno_API_Integracion_Helena_Desidia.md §Fase 5."
        )

    async def obtener_sabana(
        self,
        cedula_abogado: str,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> list[Proceso]:
        # TODO(Día 4): implementar cuando llegue contrato de Erik.
        raise NotImplementedError("Pendiente Día 4")

    async def _get_with_retry(self, path: str) -> httpx.Response:
        """RNF-10: retry con backoff exponencial en errores transitorios.

        NO reintenta 401/403 (RN de app/infrastructure/helena/CLAUDE.md).
        """
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.get(path)
                if resp.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
                    raise httpx.HTTPError(f"HTTP {resp.status_code}")
                return resp
        raise RuntimeError("Unreachable")
