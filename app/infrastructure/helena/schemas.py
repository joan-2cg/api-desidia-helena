from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso


def _parse_fecha(valor: str | None) -> datetime | None:
    if not valor:
        return None
    return datetime.fromisoformat(valor).replace(tzinfo=UTC)


def _parse_decimal(valor: Any) -> Decimal | None:
    if valor is None:
        return None
    return Decimal(str(valor))


def _parse_int(valor: Any) -> int | None:
    if valor is None or valor == "":
        return None
    return int(valor)


def raw_to_proceso(raw: dict[str, Any]) -> Proceso:
    """Convierte un item de `GET .../procesos?docabogado=` en `Proceso`.

    No incluye `documentos` — esos vienen del otro servicio y se fusionan en
    `SyncSabana` por `id_helena`.
    """
    juzgado = raw.get("juzgado")
    return Proceso(
        numero_proceso=str(raw["radicado23"]),
        id_helena=_parse_int(raw.get("id")),
        radicado23=raw.get("radicado23"),
        fecha_radicacion=_parse_fecha(raw.get("fechaRadicacion")),
        fecha_demanda=_parse_fecha(raw.get("fechaDemanda")),
        id_juzgado=raw.get("idJuzgado"),
        juzgado=juzgado,
        despacho=juzgado,
        tipo_proceso=raw.get("tipoProceso"),
        id_tipo_proceso=_parse_int(raw.get("idTipoProceso")),
        tipo_asunto=raw.get("tipoAsunto"),
        id_tipo_asunto=_parse_int(raw.get("idTipoAsunto")),
        rol=raw.get("rol"),
        id_rol=_parse_int(raw.get("idRol")),
        demanda=raw.get("demanda"),
        id_demanda=_parse_int(raw.get("idDemanda")),
        estado=raw.get("estado"),
        id_estado=_parse_int(raw.get("idEstado")),
        jurisdiccion=raw.get("jurisdiccion"),
        id_jurisdiccion=_parse_int(raw.get("idJurisdiccion")),
        cuantia=_parse_decimal(raw.get("cuantia")),
        tipo_cuantia=raw.get("tipoCuantia"),
        id_tipo_cuantia=_parse_int(raw.get("idTipoCuantia")),
        secretaria_generadora=raw.get("secretaria"),
        id_secretaria=_parse_int(raw.get("idSecretaria")),
        id_accion=_parse_int(raw.get("idAccion")),
        cedula_parte=raw.get("cedulaParte"),
        nombre_parte=raw.get("nombreParte"),
        id_lt=raw.get("idLt"),
        cedula_abogado_parte=raw.get("cedulaAbogadoParte"),
        nombre_abogado_parte=raw.get("nombreAbogadoParte"),
        apoderado_contraparte=raw.get("nombreAbogadoParte"),
        cedula_abogado_activo=raw.get("cedulaAbogado"),
        nombre_abogado=raw.get("nombreAbogado"),
    )


def raw_to_procesos(raws: list[dict[str, Any]]) -> list[Proceso]:
    """Convierte la respuesta completa de `procesos?docabogado=` (array plano)."""
    return [raw_to_proceso(item) for item in raws]


def raw_to_documentos_map(raws: list[dict[str, Any]]) -> dict[int, tuple[Documento, ...]]:
    """Convierte `documentos/files?docabogado=` en un mapa `id_helena -> documentos`.

    El servicio agrupa documentos por proceso (`idproceso`, `radicado23`) con
    un array `documentos[]` que puede venir vacío.
    """
    resultado: dict[int, tuple[Documento, ...]] = {}
    for item in raws:
        id_helena = _parse_int(item.get("idproceso"))
        if id_helena is None:
            continue
        radicado23 = str(item.get("radicado23", ""))
        documentos = tuple(
            Documento(
                numero_proceso=radicado23,
                link=doc["filePath"],
                tipo=doc.get("tipoDocumental"),
                nombre_archivo=doc.get("fileName"),
            )
            for doc in item.get("documentos", [])
        )
        resultado[id_helena] = documentos
    return resultado
