from __future__ import annotations

from dataclasses import dataclass

from app.domain.ports.helena_gateway import HelenaGatewayPort


@dataclass
class LoginHelena:
    helena: HelenaGatewayPort

    async def execute(self, usuario: str) -> None:
        """Lanza `HelenaAuthError`/`HelenaUnavailable`/`HelenaTimeout` si
        Helena rechaza las credenciales o no está disponible. El valor de
        `usuario` como `docabogado` es irrelevante para la validación —
        solo importa si Helena acepta el Basic Auth."""
        await self.helena.obtener_procesos(usuario)
