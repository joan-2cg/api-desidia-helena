"""Parsers de campos crudos de la BD legada (fechas, cuantía, cédula, chunks).

Los formatos de fecha reales fueron verificados sobre gestion_juridica.db
(2026-07-06): `Helena.Fecha` y `Apoderados.Fecha_Asignacion` son casi
siempre dd/mm/yyyy (esta última con 5 excepciones sueltas en yyyy-mm-dd);
`Expediente_Helena.Fecha_notificacion/Fecha_Creacion` son 100% yyyy-mm-dd.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

CEDULA_RE = re.compile(r"^\d{6,12}$")


def parse_fecha_dmy(valor: str | None) -> datetime | None:
    """Parsea fechas `dd/mm/yyyy` (formato real de `Helena.Fecha`)."""
    if not valor:
        return None
    try:
        return datetime.strptime(valor.strip(), "%d/%m/%Y").replace(tzinfo=UTC)
    except ValueError:
        return None


def parse_fecha_iso(valor: str | None) -> datetime | None:
    """Parsea fechas `yyyy-mm-dd` (formato real de Expediente_Helena)."""
    if not valor:
        return None
    try:
        return datetime.strptime(valor.strip(), "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None


def parse_fecha_asignacion(valor: str | None) -> datetime | None:
    """Parsea `Apoderados.Fecha_Asignacion` (formato mixto, ver docstring del módulo)."""
    if not valor:
        return None
    valor = valor.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(valor, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


def parse_cuantia(valor: str | None) -> Decimal | None:
    """Parsea `Cuantia` (TEXT, ej. '473823105.0') a Decimal(18,2)."""
    if not valor:
        return None
    try:
        return Decimal(valor.strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def chunked[T](items: Sequence[T], size: int) -> Iterator[Sequence[T]]:
    """Parte una secuencia en lotes para commits transaccionales por chunk."""
    for i in range(0, len(items), size):
        yield items[i : i + size]
