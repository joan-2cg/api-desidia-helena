# Changelog

Todas las variaciones notables del proyecto se documentan en este archivo.

El formato está basado en [Keep a Changelog 1.1.0](https://keepachangelog.com/es-ES/1.1.0/), y este proyecto se adhiere a [Semantic Versioning 2.0.0](https://semver.org/lang/es/).

## Cómo leer este archivo

- **`[Unreleased]`** — cambios en desarrollo, aún no publicados en una versión.
- **`[x.y.z] — YYYY-MM-DD`** — versión publicada. Se crea al hacer merge a `main` con tag.
- **Categorías por sección:**
  - **Added** — funcionalidades nuevas.
  - **Changed** — cambios en funcionalidad existente.
  - **Deprecated** — funcionalidad que se removerá pronto.
  - **Removed** — funcionalidad eliminada.
  - **Fixed** — correcciones de bugs.
  - **Security** — cambios relacionados con seguridad.

Los ADRs (`docs/adr/`) documentan el porqué de decisiones grandes. Este changelog documenta el qué cambió y cuándo. El `docs/diario.md` documenta el cómo se sintió el día.

---

## [Unreleased]

### Added

- Estructura Clean Architecture con 4 capas (`domain`, `application`, `infrastructure`, `interfaces`).
- Modelos SQLAlchemy con schema reestructurado: 6 tablas nuevas (`abogados`, `procesos`, `asignaciones`, `documentos`, `sync_jobs`, `audit_log`) con FKs declaradas.
- Alembic configurado con `render_as_batch=True` para SQLite. Migraciones automáticas listas.
- `FakeHelenaGateway` para desarrollo sin depender de Erik. Procesos demo determinísticos.
- Endpoint `GET /health` — reporta status, versión y modo del gateway.
- Endpoint `GET /api/v1/expediente/{numero_proceso}` — consulta expediente por ID (RF-01).
- Endpoint `POST /api/v1/sabana/sync` — sincroniza sábana por cédula + rango (RF-02 a RF-04, RF-06).
- Excepciones tipadas del dominio (`DesidiaAPIError` y 8 subclases) con mapeo HTTP automático.
- Logging estructurado con `structlog` y redacción de PII (cédulas, correos).
- Cliente HTTP `HelenaHttpGateway` (stub) con `httpx` + `tenacity` + `keyring`. Pendiente adapter real cuando llegue el contrato de Erik.
- Suite inicial de tests: 4 unit domain + 4 unit application + 3 e2e = 11 tests verdes.
- Documentación exhaustiva: `README.md`, `CLAUDE.md` raíz, 10 `CLAUDE.md` por capa, `CONTRIBUTING.md`, `LICENSE`, `docs/architecture.md`, `docs/glossary.md`, `docs/runbook.md`, `docs/diario.md`, `docs/reference/README.md`.
- 5 Architecture Decision Records: 0001 ACL, 0002 SQLite con SQLAlchemy, 0003 Basic Auth por request, 0004 Sync por fecha_asignacion, 0005 Solo procesos en gestión.
- 9 slash commands para Claude Code: `/roadmap`, `/next`, `/preguntas-abiertas`, `/adr-nuevo`, `/test`, `/diario`, `/update-docs`, `/health-check`, `/explicar-decision`.
- `scripts/setup_credentials.py` — inicialización de credenciales de Helena en keyring.
- Migración Alembic baseline (`bf5af917a23e`): crea las 6 tablas del schema reestructurado (`abogados`, `procesos`, `asignaciones`, `documentos`, `sync_jobs`, `audit_log`) sobre la BD de desarrollo.
- `scripts/migrate_legacy_data.py` implementado: traspasa el histórico real de Desidia (`Helena`, `Data_Proceso`, `Apoderados`, `Expediente_Helena`) a la BD reestructurada, filtrando por RN-04 (solo procesos "en gestión"). Idempotente (UPSERT), con modo `--dry-run` para pruebas sin persistir.
- 5 tests de integración (`tests/integration/test_migrate_legacy.py`) con BD legada sintética: filtro RN-04, validación de cédula, fechas en formato mixto, idempotencia y `--dry-run`.

### Changed

- `scripts/migrate_legacy_data.py` dividido en el paquete `scripts/migrate_legacy/` (un archivo por etapa: `abogados.py`, `procesos.py`, `asignaciones.py`, `documentos.py`, `parsing.py`, `db.py`, `reporte.py`) para mantener cada archivo bajo ~130 líneas.

### Deprecated

- Nada aún.

### Removed

- Eliminado `app/domain/test.py` (archivo residual sin uso; violaba la convención de "cero tests dentro de `app/`").

### Fixed

- Corregido bug de transacción ambigua en `--dry-run` del script de migración (`engine.begin()` + rollback manual podía dejar filas persistidas por error).
- Los scripts operativos (`migrate_legacy_data.py`, `setup_credentials.py`) ahora funcionan sin importar desde qué carpeta se invoquen, y muestran un mensaje claro (no un traceback) si falta activar el entorno virtual.

### Security

- Credenciales Helena gestionadas por `keyring` (Windows Credential Locker). Nunca en `.env` versionado ni en código.
- Bind exclusivo a `127.0.0.1` — API no accesible desde red externa.
- Redacción de PII en logs (cédulas y correos enmascarados antes de escribir a archivo).

---

<!--
## [1.0.0] — 2026-07-08

Primera versión estable. Entrega oficial a la Subsecretaría de Defensa.

### Added
- ...

### Fixed
- ...
-->

<!--
Plantilla para nuevas versiones. Al crear un tag `vX.Y.Z` en `main`,
mover todo lo de `[Unreleased]` a una nueva sección con la fecha:

## [X.Y.Z] — YYYY-MM-DD

### Added
### Changed
### Deprecated
### Removed
### Fixed
### Security

Y dejar `[Unreleased]` vacío con todas las categorías listas.
-->
