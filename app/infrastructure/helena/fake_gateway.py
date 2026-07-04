"""FakeHelenaGateway — implementación en memoria para dev y tests.

Ver app/infrastructure/helena/CLAUDE.md.

Permite trabajar todo el fin de semana sin depender de que Erik entregue
los servicios reales. Datos determinísticos para reproducibilidad en tests.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from app.domain.entities.apoderado import Apoderado
from app.domain.entities.asignacion import Asignacion
from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso


class FakeHelenaGateway:
    """Gateway falso con procesos de ejemplo.

    Convención: números de proceso empiezan con 'NP-DEMO-'.
    Cédula de ejemplo: '43567890'.
    Ampliar `_seed()` cuando aparezcan casos de borde nuevos (finalizados,
    multiapoderados, sin apoderado activo, etc.).
    """

    def __init__(self, procesos: list[Proceso] | None = None) -> None:
        self._procesos: dict[str, Proceso] = {
            p.numero_proceso: p for p in (procesos or self._seed())
        }

    async def obtener_expediente(self, numero_proceso: str) -> Proceso | None:
        return self._procesos.get(numero_proceso.upper())

    async def obtener_sabana(
        self,
        cedula_abogado: str,
        fecha_desde: date | None = None,
        fecha_hasta: date | None = None,
    ) -> list[Proceso]:
        candidatos = [
            p for p in self._procesos.values()
            if p.cedula_abogado_activo == cedula_abogado
        ]
        if fecha_desde or fecha_hasta:
            filtrados: list[Proceso] = []
            for p in candidatos:
                asignacion = p.asignacion_activa()
                if not asignacion:
                    continue
                fa = asignacion.fecha_asignacion.date()
                if fecha_desde and fa < fecha_desde:
                    continue
                if fecha_hasta and fa > fecha_hasta:
                    continue
                filtrados.append(p)
            return filtrados
        return candidatos

    @staticmethod
    def _seed() -> list[Proceso]:
        """Datos determinísticos para desarrollo. Ampliar en Día 1 tarde."""
        now = datetime.now(timezone.utc)
        proceso_1 = Proceso(
            numero_proceso="NP-DEMO-001",
            tipo_proceso="Demandas",
            solicitante="Ana María Pérez López",
            despacho="Juzgado 01 Civil del Circuito de Medellín",
            estado="Activo",
            fecha_registro=datetime(2024, 3, 15, tzinfo=timezone.utc),
            helena_tema="Responsabilidad Contractual",
            helena_subtema="Incumplimiento",
            apoderado_contraparte="Juan Rodríguez",
            secretaria_generadora="Secretaría Jurídica",
            cuantia=Decimal("50000000.00"),
            cedula_abogado_activo="43567890",
            fetched_at=now,
            asignaciones=(
                Asignacion(
                    numero_proceso="NP-DEMO-001",
                    cedula_abogado="43567890",
                    fecha_asignacion=datetime(2026, 3, 15, tzinfo=timezone.utc),
                    estado="Activo",
                ),
            ),
            documentos=(
                Documento(
                    numero_proceso="NP-DEMO-001",
                    link="https://helena-demo/doc/xyz.pdf",
                    tipo="Demanda inicial",
                    fecha_creacion=datetime(2024, 3, 14, tzinfo=timezone.utc),
                    nombre_archivo="demanda_ana_perez.pdf",
                ),
            ),
            apoderados_helena=(
                Apoderado(
                    identificacion="1234567890",
                    nombre="Luis Alfredo Londoño Sánchez",
                    fecha_asignacion=datetime(2024, 3, 15, tzinfo=timezone.utc),
                    estado="Activo",
                ),
            ),
        )
        proceso_2 = Proceso(
            numero_proceso="NP-DEMO-002",
            tipo_proceso="Tutelas",
            solicitante="Carlos Andrés Ramírez",
            despacho="Juzgado 05 Administrativo de Medellín",
            estado="Activo",
            fecha_registro=datetime(2025, 8, 20, tzinfo=timezone.utc),
            helena_tema="Derecho de petición",
            cedula_abogado_activo="43567890",
            fetched_at=now,
            asignaciones=(
                Asignacion(
                    numero_proceso="NP-DEMO-002",
                    cedula_abogado="43567890",
                    fecha_asignacion=datetime(2025, 8, 20, tzinfo=timezone.utc),
                    estado="Activo",
                ),
            ),
        )
        return [proceso_1, proceso_2]
