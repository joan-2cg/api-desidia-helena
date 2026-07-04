# ADR 0002 — SQLite con SQLAlchemy async como BD inicial

## Estado
Aceptada — 3 jul 2026.

## Contexto

Plazo de 7 días (2 al 8 jul 2026). 5 usuarios concurrentes máximo (4 abogados
con tercería + 1 técnico administrativo). La BD actual de Desidia
(`gestion_juridica.db`) ya usa SQLite en modo WAL. El `config.ini` del RPA
tiene un stub de configuración PostgreSQL, indicando que la migración a Postgres
está considerada a futuro.

Erik en la reunión mencionó que no hay tiempo para infraestructura adicional.

## Decisión

Usar **SQLite (WAL) con SQLAlchemy 2.0 async + Alembic** para migraciones.

- El schema nuevo se define en `app/infrastructure/persistence/models.py`.
- Se aplica sobre el mismo `gestion_juridica.db` que Desidia consume.
- Alembic configurado con `render_as_batch=True` (obligatorio para SQLite dado
  su soporte limitado de ALTER).
- Driver async: `aiosqlite`. Driver sync (para Alembic): `sqlite3` estándar.

## Consecuencias

**Positivas:**
- Cero infraestructura que instalar (Postgres, backup, HA). Cero downtime en el equipo de los abogados.
- SQLite WAL soporta bien 5 usuarios (múltiples lectores concurrentes + 1 escritor).
- Coherente con el estado actual de Desidia.
- Migración futura a PostgreSQL implica cambiar `DATABASE_URL` en `.env`
  (`sqlite+aiosqlite://` → `postgresql+asyncpg://`). Los modelos SQLAlchemy,
  los repos y las migraciones Alembic no cambian.

**Negativas:**
- SQLite no soporta múltiples writers concurrentes reales. Con 50+ usuarios
  concurrentes habrá contención.
- Sin CDC nativo (change data capture). Para sync incremental se necesita
  cursor manual (por `fecha_asignacion`).
- Backups requieren coordinación con WAL (usar la API `.backup()` nativa).

## Alternativas consideradas

1. **PostgreSQL local por equipo** — Rechazada. Requiere instalación, servicio, backup. Fuera de plazo.
2. **PostgreSQL centralizado** — Rechazada. Requiere infraestructura, VLAN, permisos. El propio Erik enunció problemas de VLAN e IPs dinámicas.
3. **DuckDB** — Rechazada. Excelente para analítica pero soporte async limitado.
4. **Conservar el esquema plano viejo** — Rechazada. Erik explícitamente pidió reestructurar (21:13).

## Archivos afectados

- `app/infrastructure/persistence/models.py` (definición del schema)
- `app/infrastructure/persistence/database.py` (engine + session)
- `app/infrastructure/persistence/repositories/proceso_repository.py` (UPSERT SQLite)
- `app/infrastructure/persistence/migrations/env.py` (Alembic con batch mode)
- `alembic.ini` (sqlalchemy.url)
- `.env.example` (DB_PATH)
