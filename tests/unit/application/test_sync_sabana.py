"""Tests del use case SyncSabana. Ver app/application/CLAUDE.md.

RNF-09: no debe permitir sync concurrente para la misma cédula
(`SyncYaEnCurso`). RNF-10: cada ejecución queda registrada en `sync_jobs`.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.application.use_cases.sync_sabana import SyncSabana
from app.domain.entities.documento import Documento
from app.domain.entities.proceso import Proceso
from app.domain.entities.sync_job import SyncJob
from app.domain.exceptions import CedulaInvalida, RangoFechasInvertido, SyncYaEnCurso

_PROCESO = Proceso(
    numero_proceso="05001333014201600123",
    id_helena=1,
    estado="gestión",
    cedula_abogado_activo="43567890",
)


class _FakeHelena:
    def __init__(self, falla: bool = False) -> None:
        self.falla = falla

    async def obtener_procesos(self, cedula_abogado: str) -> list[Proceso]:  # noqa: ARG002
        if self.falla:
            raise RuntimeError("Helena no disponible")
        return [_PROCESO]

    async def obtener_documentos(self, _cedula_abogado: str) -> dict[int, tuple[Documento, ...]]:
        return {1: ()}


class _FakeProcesoRepo:
    async def get_by_numero(self, numero_proceso: str) -> Proceso | None:  # noqa: ARG002
        return None

    async def upsert(self, proceso: Proceso) -> None:
        pass

    async def upsert_many(self, procesos: list[Proceso]) -> tuple[int, int]:
        return len(procesos), 0


class _FakeSyncJobRepo:
    def __init__(self, en_curso: bool = False) -> None:
        self.en_curso = en_curso
        self.jobs: dict[str, SyncJob] = {}

    async def hay_en_curso(self, cedula_abogado: str) -> bool:  # noqa: ARG002
        return self.en_curso

    async def crear(self, job: SyncJob) -> None:
        self.jobs[job.job_id] = job

    async def marcar_finalizado(self, job_id: str, estado: str, resumen_json: str | None) -> None:
        job = self.jobs[job_id]
        self.jobs[job_id] = SyncJob(
            job_id=job.job_id,
            cedula_abogado=job.cedula_abogado,
            estado=estado,
            iniciado_at=job.iniciado_at,
            fecha_desde=job.fecha_desde,
            fecha_hasta=job.fecha_hasta,
            finalizado_at=datetime.now(UTC),
            resumen_json=resumen_json,
        )

    async def get(self, job_id: str) -> SyncJob | None:
        return self.jobs.get(job_id)


async def test_sync_sabana_exitoso_marca_job_completado() -> None:
    sync_job_repo = _FakeSyncJobRepo()
    use_case = SyncSabana(
        helena=_FakeHelena(), proceso_repo=_FakeProcesoRepo(), sync_job_repo=sync_job_repo
    )
    resumen = await use_case.execute("43567890")

    assert resumen.procesos_recibidos == 1
    assert resumen.job_id
    assert sync_job_repo.jobs[resumen.job_id].estado == "completado"


async def test_sync_sabana_rechaza_si_ya_hay_uno_en_curso() -> None:
    use_case = SyncSabana(
        helena=_FakeHelena(),
        proceso_repo=_FakeProcesoRepo(),
        sync_job_repo=_FakeSyncJobRepo(en_curso=True),
    )
    with pytest.raises(SyncYaEnCurso):
        await use_case.execute("43567890")


async def test_sync_sabana_marca_job_error_si_helena_falla() -> None:
    sync_job_repo = _FakeSyncJobRepo()
    use_case = SyncSabana(
        helena=_FakeHelena(falla=True), proceso_repo=_FakeProcesoRepo(), sync_job_repo=sync_job_repo
    )
    with pytest.raises(RuntimeError):
        await use_case.execute("43567890")

    assert len(sync_job_repo.jobs) == 1
    job = next(iter(sync_job_repo.jobs.values()))
    assert job.estado == "error"


async def test_sync_sabana_valida_cedula() -> None:
    use_case = SyncSabana(
        helena=_FakeHelena(), proceso_repo=_FakeProcesoRepo(), sync_job_repo=_FakeSyncJobRepo()
    )
    with pytest.raises(CedulaInvalida):
        await use_case.execute("abc")


async def test_sync_sabana_valida_rango_fechas() -> None:
    use_case = SyncSabana(
        helena=_FakeHelena(), proceso_repo=_FakeProcesoRepo(), sync_job_repo=_FakeSyncJobRepo()
    )
    with pytest.raises(RangoFechasInvertido):
        await use_case.execute(
            "43567890", fecha_desde=date(2026, 1, 1), fecha_hasta=date(2025, 1, 1)
        )


async def test_sync_sabana_advierte_si_piden_rango_de_fechas() -> None:
    use_case = SyncSabana(
        helena=_FakeHelena(), proceso_repo=_FakeProcesoRepo(), sync_job_repo=_FakeSyncJobRepo()
    )
    resumen = await use_case.execute("43567890", fecha_desde=date(2025, 1, 1))
    assert any("P-09" in w for w in resumen.warnings)
