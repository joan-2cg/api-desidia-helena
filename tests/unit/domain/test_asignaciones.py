"""Tests de reglas de asignación. Ver app/domain/CLAUDE.md."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.entities.asignacion import Asignacion
from app.domain.rules.asignaciones import (
    encontrar_asignacion_activa,
    es_asignacion_reciente,
)


def _asig(cedula: str, dia: int, activa: bool = True) -> Asignacion:
    return Asignacion(
        numero_proceso="NP-001",
        cedula_abogado=cedula,
        fecha_asignacion=datetime(2026, 3, dia, tzinfo=UTC),
        estado="Activo" if activa else "Retirado",
        fecha_fin=None if activa else datetime(2026, 3, dia + 1, tzinfo=UTC),
    )


def test_encontrar_asignacion_activa_retorna_none_si_no_hay_activas() -> None:
    result = encontrar_asignacion_activa([_asig("1", 1, activa=False)])
    assert result is None


def test_encontrar_asignacion_activa_retorna_la_mas_reciente() -> None:
    result = encontrar_asignacion_activa(
        [
            _asig("1", 1),
            _asig("2", 5),
            _asig("3", 3),
        ]
    )
    assert result is not None
    assert result.cedula_abogado == "2"


def test_es_asignacion_reciente_true_cuando_supera_umbral() -> None:
    umbral = datetime(2026, 3, 10, tzinfo=UTC)
    assert es_asignacion_reciente(_asig("1", 15), umbral) is True


def test_es_asignacion_reciente_false_cuando_es_anterior() -> None:
    umbral = datetime(2026, 3, 10, tzinfo=UTC)
    assert es_asignacion_reciente(_asig("1", 5), umbral) is False
