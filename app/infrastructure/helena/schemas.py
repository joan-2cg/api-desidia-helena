"""Adapter: JSON crudo de Helena → entidades del dominio.

⚠️  STUB. Se completa con el contrato real que Erik entregue (P-03, P-04).

Ver app/infrastructure/helena/CLAUDE.md §"Contrato esperado de Erik".

Si Erik hereda campos posicionales del portal actual (primero, segundo,
tercero, ...), este archivo los mapea a la estructura semántica. El
Update_Helena_API.py v3 del proyecto RPA legado tiene el patrón de
referencia (líneas 240-270).
"""

from __future__ import annotations

from typing import Any

from app.domain.entities.proceso import Proceso


def raw_to_proceso(_raw: dict[str, Any]) -> Proceso:
    """Convierte el JSON de Helena en Proceso.

    TODO(Día 4): implementar según contrato real de Erik.
    Pasos esperados:
      1. Normalizar nombres de campos (aplicar mapping posicional si aplica).
      2. Parsear fechas según formato de P-04.
      3. Convertir cuantía de str a Decimal.
      4. Construir sub-entidades: Documento, Apoderado, Asignacion.
      5. Retornar Proceso con tuple() en colecciones para inmutabilidad.
    """
    raise NotImplementedError("Pendiente contrato de Erik. Ver P-03, P-04 en CLAUDE.md §14")


def raw_to_sabana_items(_raw: dict[str, Any]) -> list[Proceso]:
    """Convierte lista plana de la sábana en lista de Proceso.

    TODO(Día 4): implementar según contrato real de Erik.
    """
    raise NotImplementedError("Pendiente contrato de Erik")
