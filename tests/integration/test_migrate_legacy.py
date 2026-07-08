"""Tests de integración para scripts/migrate_legacy_data.py.

Usa una BD legada SINTÉTICA (no el archivo real de 432 MB) con el mismo
schema exacto verificado sobre gestion_juridica.db. Cubre:
  - RN-04: solo se migran procesos con Estado == "gestión".
  - P-01/P-02: Identificacion no numérica se excluye del catálogo abogados.
  - Fecha_Asignacion con formato mixto (dd/mm/yyyy y yyyy-mm-dd).
  - RNF-09: idempotencia (correr dos veces = mismo estado).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from app.infrastructure.persistence.models import Base
from scripts.migrate_legacy.abogados import migrar_abogados
from scripts.migrate_legacy.asignaciones import migrar_asignaciones
from scripts.migrate_legacy.documentos import migrar_documentos
from scripts.migrate_legacy.procesos import construir_mapa_asignacion_activa, migrar_procesos


def _crear_legacy_sintetica(path: Path) -> None:
    """Crea una BD legada mínima con el schema real (columnas exactas)."""
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE Helena (
            Numero_Proceso TEXT, Tipo_Proceso TEXT, Solicitante TEXT,
            Despacho TEXT, Estado TEXT, Abogado TEXT, Fecha TEXT
        );
        CREATE TABLE Data_Proceso (
            Numero_Proceso TEXT, Helena_Tema TEXT, Helena_Subtema TEXT,
            Apoderado_Contraparte TEXT, Secretaria_Generadora TEXT,
            Cuantia TEXT, Link_Exp_Rama TEXT, Link_Litigio TEXT
        );
        CREATE TABLE Apoderados (
            id INTEGER PRIMARY KEY, Numero_Proceso TEXT, Identificacion TEXT,
            Nombre TEXT, Fecha_Asignacion TEXT, Estado TEXT
        );
        CREATE TABLE Expediente_Helena (
            id INTEGER PRIMARY KEY, Numero_Proceso TEXT, Link TEXT, Tipo TEXT,
            Fecha_notificacion TEXT, Fecha_Creacion TEXT, Nombre_Archivo TEXT
        );
        """)
    con.executemany(
        "INSERT INTO Helena VALUES (?,?,?,?,?,?,?)",
        [
            ("NP-001", "Demandas", "Ana Pérez", "Juzgado 1", "gestión", "x", "01/03/2024"),
            ("NP-002", "Tutelas", "Luis Gómez", "Juzgado 2", "cerrado", "x", "05/06/2020"),
            ("NP-003", "Demandas", "Marta Ruiz", "Juzgado 3", "gestión", "x", "10/01/2025"),
        ],
    )
    con.executemany(
        "INSERT INTO Data_Proceso VALUES (?,?,?,?,?,?,?,?)",
        [
            ("NP-001", "Tema A", "Sub A", None, "Sec Jurídica", "1000000.0", None, None),
            ("NP-003", "Tema B", "Sub B", None, "Sec Jurídica", "0", None, None),
        ],
    )
    con.executemany(
        "INSERT INTO Apoderados (Numero_Proceso, Identificacion, Nombre, "
        "Fecha_Asignacion, Estado) VALUES (?,?,?,?,?)",
        [
            ("NP-001", "43567890", "Luis Londoño", "01/03/2024", "Activo"),
            ("NP-001", "43567890", "Luis Londoño", "2019-01-16", ""),
            ("NP-002", "12345678", "Carlos Mejía", "05/06/2020", "Activo"),
            ("NP-003", "saneamientosistema", "Saneamiento", "10/01/2025", "Activo"),
        ],
    )
    con.executemany(
        "INSERT INTO Expediente_Helena (Numero_Proceso, Link, Tipo, "
        "Fecha_notificacion, Fecha_Creacion, Nombre_Archivo) VALUES (?,?,?,?,?,?)",
        [
            ("NP-001", "https://x/doc1.pdf", "Demanda", "2024-03-02", "2024-03-01", "doc1.pdf"),
            ("NP-002", "https://x/doc2.pdf", "Fallo", "2020-06-06", "2020-06-05", "doc2.pdf"),
        ],
    )
    con.commit()
    con.close()


@pytest.fixture
def legacy_con(tmp_path: Path) -> sqlite3.Connection:
    path = tmp_path / "legacy.db"
    _crear_legacy_sintetica(path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    yield con
    con.close()


@pytest.fixture
def target_engine(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'nuevo.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _migrar_todo(legacy_con, target_engine, dry_run: bool = False):
    reporte_abogados, cedulas = migrar_abogados(legacy_con, target_engine, 500, dry_run)
    mapa = construir_mapa_asignacion_activa(legacy_con, cedulas)
    reporte_procesos, migrados = migrar_procesos(
        legacy_con, target_engine, 500, dry_run, mapa, None
    )
    reporte_asignaciones = migrar_asignaciones(
        legacy_con, target_engine, 500, dry_run, cedulas, migrados
    )
    reporte_documentos = migrar_documentos(legacy_con, target_engine, 500, dry_run, migrados)
    return reporte_abogados, reporte_procesos, reporte_asignaciones, reporte_documentos


def test_rn04_solo_migra_procesos_en_gestion(legacy_con, target_engine):
    _, reporte_procesos, _, _ = _migrar_todo(legacy_con, target_engine)

    assert reporte_procesos.migradas == 2  # NP-001 y NP-003; NP-002 es "cerrado"
    with target_engine.connect() as conn:
        numeros = {r[0] for r in conn.execute(text("SELECT numero_proceso FROM procesos"))}
    assert numeros == {"NP-001", "NP-003"}


def test_identificacion_no_numerica_se_excluye_del_catalogo(legacy_con, target_engine):
    reporte_abogados, cedulas = migrar_abogados(legacy_con, target_engine, 500, False)

    assert "saneamientosistema" not in cedulas
    assert "43567890" in cedulas
    assert any("saneamientosistema" in w for w in reporte_abogados.warnings)


def test_fecha_asignacion_formato_mixto_se_parsea(legacy_con, target_engine):
    _migrar_todo(legacy_con, target_engine)
    with target_engine.connect() as conn:
        fechas = [
            r[0]
            for r in conn.execute(
                text("SELECT fecha_asignacion FROM asignaciones WHERE numero_proceso='NP-001'")
            )
        ]
    # Dos asignaciones para NP-001: una en dd/mm/yyyy, otra en yyyy-mm-dd.
    assert len(fechas) == 2


def test_migracion_es_idempotente(legacy_con, target_engine):
    _migrar_todo(legacy_con, target_engine)
    with target_engine.connect() as conn:
        conteo_1 = {
            tabla: conn.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            for tabla in ("abogados_helena", "procesos", "asignaciones", "documentos")
        }

    _migrar_todo(legacy_con, target_engine)
    with target_engine.connect() as conn:
        conteo_2 = {
            tabla: conn.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            for tabla in ("abogados_helena", "procesos", "asignaciones", "documentos")
        }

    assert conteo_1 == conteo_2


def test_dry_run_no_persiste_nada(legacy_con, target_engine):
    _migrar_todo(legacy_con, target_engine, dry_run=True)
    with target_engine.connect() as conn:
        for tabla in ("abogados_helena", "procesos", "asignaciones", "documentos"):
            conteo = conn.execute(text(f"SELECT COUNT(*) FROM {tabla}")).scalar()
            assert conteo == 0, f"{tabla} tiene {conteo} filas tras un dry-run"
