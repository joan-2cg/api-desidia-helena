"""Tests del adapter raw_to_proceso/raw_to_procesos (app/infrastructure/helena/schemas.py).

Contrato real de Helena, confirmado con Erik. Ver app/infrastructure/helena/CLAUDE.md.
"""

from __future__ import annotations

from app.infrastructure.helena.schemas import raw_to_proceso

_RAW_PROCESO = {
    "id": 30378,
    "radicado23": "05001333302120150008900",
    "fechaRadicacion": "2015-04-09 00:00:00",
    "fechaDemanda": "2015-04-09",
    "idJuzgado": "050013333021",
    "juzgado": "juzgado 021 administrativo  de medellín oral",
    "idTipoProceso": 11,
    "tipoProceso": "nulidad y restablecimiento del derecho",
    "idEstado": 13,
    "estado": "gestión",
    "cuantia": 0,
    "anioDecision": 4,
    "idSecretaria": 20,
    "secretaria": "secretaría de gestión humana y servicio a la ciudadanía",
    "cedulaAbogado": "1031126784",
    "nombreAbogado": "erik neftali ruiz mora",
    "fechaAsignacion": "2025-11-11 15:20:25.146478",
}


def test_raw_to_proceso_mapea_anio_decision() -> None:
    """P-10 resuelta 7 jul con Erik: anioDecision es relevante (años
    estimados de resolución). division/idAccion se confirmaron irrelevantes."""
    proceso = raw_to_proceso(_RAW_PROCESO)

    assert proceso.anio_decision == 4


def test_raw_to_proceso_anio_decision_cero_no_se_confunde_con_ausente() -> None:
    raw = {**_RAW_PROCESO, "anioDecision": 0}

    proceso = raw_to_proceso(raw)

    assert proceso.anio_decision == 0


def test_raw_to_proceso_construye_asignacion_activa_desde_fecha_asignacion() -> None:
    """P-09 resuelta 8 jul con Erik: Helena ahora expone fechaAsignacion."""
    proceso = raw_to_proceso(_RAW_PROCESO)

    asignacion = proceso.asignacion_activa()
    assert asignacion is not None
    assert asignacion.numero_proceso == "05001333302120150008900"
    assert asignacion.cedula_abogado == "1031126784"
    assert asignacion.fecha_asignacion.isoformat().startswith("2025-11-11T15:20:25")
    assert asignacion.estado == "Activo"


def test_raw_to_proceso_sin_fecha_asignacion_no_crea_asignacion() -> None:
    raw = {k: v for k, v in _RAW_PROCESO.items() if k != "fechaAsignacion"}

    proceso = raw_to_proceso(raw)

    assert proceso.asignaciones == ()
    assert proceso.asignacion_activa() is None
