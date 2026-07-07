"""Use case: validar credenciales UME contra Helena antes de cachear la sesión.

Cubre un hueco de seguridad detectado el 7 jul: el login original (ADR-0006)
no validaba nada porque Helena no expone un endpoint dedicado de validación
de credenciales — cualquier usuario/contraseña quedaba "autenticado" en el
caché de sesión. Confirmado con Helena real: `obtener_procesos` (el mismo
método que ya usa `SyncSabana`) responde 401/403 si el Basic Auth es
inválido, y 200 (aunque sea con un array vacío) para cualquier `docabogado`
no vacío si las credenciales son correctas. Reusamos ese comportamiento en
vez de inventar un endpoint nuevo en Helena.
"""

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
