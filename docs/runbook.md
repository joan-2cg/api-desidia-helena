# Runbook operativo — API Desidia ↔ Helena

Instrucciones concretas para operar la API en producción y en desarrollo.

## Instalación inicial en un equipo (una sola vez)

```powershell
# Clonar
git clone <url-repo> C:\RPA\api_desidia_helena
cd C:\RPA\api_desidia_helena

# Venv y dependencias
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"

# Configuración
Copy-Item .env.example .env
notepad .env   # ajustar HELENA_BASE_URL, HELENA_GATEWAY_MODE

# Credenciales (solo si HELENA_GATEWAY_MODE=real)
python scripts\setup_credentials.py

# BD
alembic upgrade head

# Verificar
pytest --tb=short
uvicorn app.main:app --host 127.0.0.1 --port 8000
# Abre http://127.0.0.1:8000/docs
```

## Arrancar la API en producción

Se integra al `Iniciar_ControlDesidia.bat` de Desidia. Ejemplo de línea:

```bat
start /B uvicorn app.main:app --host 127.0.0.1 --port 8000
python main2.py
```

## Detener la API

`Ctrl+C` en la consola de uvicorn. En background: matar el proceso Python que
escucha en 8000 (`Get-NetTCPConnection -LocalPort 8000 | Select OwningProcess`).

## Ver logs en vivo

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000 > logs\api.log 2>&1
Get-Content logs\api.log -Wait -Tail 20
```

## Reiniciar credenciales de Helena

```powershell
python scripts\setup_credentials.py
```

## Migraciones de BD

```powershell
# Aplicar migraciones pendientes
alembic upgrade head

# Ver historial
alembic history --verbose

# Rollback una migración
alembic downgrade -1

# Rollback completo
alembic downgrade base

# Generar nueva migración desde cambios en models.py
alembic revision --autogenerate -m "descripcion clara"
```

## Semáforo de salud

```powershell
curl http://127.0.0.1:8000/health
# Esperado: {"status":"ok","version":"0.1.0","gateway_mode":"fake|real"}
```

Desidia consulta este endpoint cada 30 segundos para pintar semáforo verde/rojo.

## Cambiar de modo Fake a Real (Día 4)

1. Editar `.env`: `HELENA_GATEWAY_MODE=real`.
2. Asegurar credenciales en keyring (`python scripts\setup_credentials.py`).
3. Reiniciar uvicorn.
4. Verificar con `curl http://127.0.0.1:8000/api/v1/expediente/{NP-REAL}`.

## Rollback de emergencia

Si algo sale mal en producción:

1. Editar `.env`: `HELENA_GATEWAY_MODE=fake` (evita llamadas reales).
2. Reiniciar uvicorn.
3. Reportar en `docs/diario.md` con el error.
4. Analizar logs en `logs/api_YYYY-MM-DD.log`.

## Backup de BD

```powershell
# Copia en línea segura (SQLite en modo WAL)
python -c "import sqlite3; sqlite3.connect('data\api_desidia.db').backup(sqlite3.connect(f'data\backup_{__import__('datetime').datetime.now():%Y%m%d_%H%M%S}.db'))"
```

## Contactos ante incidencias

| Situación | Contacto |
|---|---|
| API no arranca / errores de código | Miguel Villegas (mentor). En su ausencia, Joan Sebastián. |
| Helena no responde / auth error | Erik Neftali Ruiz (Centro de Competencias). |
| Preguntas de arquitectura / diseño | Fabián Alexander Zapata. |
| Autorizaciones / permisos / horas extra | Reinaldo Villarreal (Rey). |
| Aranda / coordinación | Leidy (Analítica Secretaría General). |
