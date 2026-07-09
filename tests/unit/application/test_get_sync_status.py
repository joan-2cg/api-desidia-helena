"""Tests del use case GetSyncStatus. Ver app/application/CLAUDE.md."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.use_cases.get_sync_status import GetSyncStatus
from app.domain.entities.sync_job import SyncJob
from app.domain.exceptions import SyncJobNoEncontrado

_JOB = SyncJob(
    job_id="abc123",
    cedula_abogado="43567890",
    estado="completado",
    iniciado_at=datetime.now(UTC),
)


class _FakeSyncJobRepo:
    def __init__(self, jobs: dict[str, SyncJob] | None = None) -> None:
        self._jobs = jobs or {}

    async def hay_en_curso(self, cedula_abogado: str) -> bool:  # noqa: ARG002
        return False

    async def crear(self, job: SyncJob) -> None:
        self._jobs[job.job_id] = job

    async def marcar_finalizado(self, job_id: str, estado: str, resumen_json: str | None) -> None:
        pass

    async def get(self, job_id: str) -> SyncJob | None:
        return self._jobs.get(job_id)


async def test_get_sync_status_retorna_job_conocido() -> None:
    use_case = GetSyncStatus(sync_job_repo=_FakeSyncJobRepo({"abc123": _JOB}))
    job = await use_case.execute("abc123")
    assert job.estado == "completado"


async def test_get_sync_status_job_no_encontrado() -> None:
    use_case = GetSyncStatus(sync_job_repo=_FakeSyncJobRepo())
    with pytest.raises(SyncJobNoEncontrado):
        await use_case.execute("no-existe")
