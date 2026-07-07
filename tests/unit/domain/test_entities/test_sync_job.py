"""Tests de invariantes de SyncJob. Ver app/domain/CLAUDE.md."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.domain.entities.sync_job import SyncJob


def test_sync_job_requiere_job_id() -> None:
    with pytest.raises(ValueError, match="job_id"):
        SyncJob(
            job_id="", cedula_abogado="123", estado="en_progreso", iniciado_at=datetime.now(UTC)
        )


def test_sync_job_valida_estado() -> None:
    with pytest.raises(ValueError, match="estado"):
        SyncJob(
            job_id="abc123",
            cedula_abogado="123",
            estado="no_valido",
            iniciado_at=datetime.now(UTC),
        )


def test_sync_job_esta_en_curso() -> None:
    job = SyncJob(
        job_id="abc123", cedula_abogado="123", estado="en_progreso", iniciado_at=datetime.now(UTC)
    )
    assert job.esta_en_curso() is True

    job_completado = SyncJob(
        job_id="abc123", cedula_abogado="123", estado="completado", iniciado_at=datetime.now(UTC)
    )
    assert job_completado.esta_en_curso() is False
