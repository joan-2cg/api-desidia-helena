# Runbook operativo — API Desidia ↔ Helena

> Guía única de instalación, ejecución y operación. Los pasos de esta guía
> están verificados: se probaron de punta a punta (migración desde cero,
> arranque de la API, respuesta de sus endpoints) antes de documentarlos.

## Tabla de contenido

- [Requisitos previos](#requisitos-previos)
- [Instalación inicial en un equipo nuevo](#instalación-inicial-en-un-equipo-nuevo)
- [Correr la API en desarrollo](#correr-la-api-en-desarrollo)
- [Verificar que la instalación quedó bien](#verificar-que-la-instalación-quedó-bien)
- [Problemas comunes al arrancar](#problemas-comunes-al-arrancar)
- [Probar con credenciales reales de Helena](#probar-con-credenciales-reales-de-helena)
- [Prueba de fuego: resincronizar desde cero](#prueba-de-fuego-resincronizar-desde-cero)
- [Arrancar la API en producción (equipo de un abogado)](#arrancar-la-api-en-producción-equipo-de-un-abogado)
- [Detener la API](#detener-la-api)
- [Ver logs en vivo](#ver-logs-en-vivo)
- [Migraciones de base de datos](#migraciones-de-base-de-datos)
- [Header `X-Desidia-Client` — troubleshooting](#header-x-desidia-client--troubleshooting)
- [Backup de la base de datos](#backup-de-la-base-de-datos)
- [Contactos ante incidencias](#contactos-ante-incidencias)

---

## Requisitos previos

Antes de empezar, confirma que tienes lo siguiente instalado:

```powershell
py -3.13 --version
git --version
```

- **Python 3.13 exacto** (`pyproject.toml` fija `>=3.13,<3.15`) — si el
  comando de arriba falla o muestra otra versión, instala Python 3.13 desde
  [python.org](https://www.python.org/downloads/) y marca "Add to PATH"
  durante la instalación. No sirve cualquier Python 3.x.
- **Windows 10/11** — Control Desidia es una aplicación Windows; la API en
  sí es portable, pero esta guía usa comandos de PowerShell.
- **~250 MB libres en disco** (entorno virtual + dependencias + base de
  datos de desarrollo).

## Instalación inicial en un equipo nuevo

```powershell
# 1. Clonar
git clone https://github.com/joan-2cg/api-desidia-helena.git
cd api-desidia-helena

# 2. Entorno virtual
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Dependencias (incluye herramientas de desarrollo: pytest, ruff, mypy...)
python -m pip install --upgrade pip
pip install -e ".[dev]"

# 4. Configuración
Copy-Item .env.example .env
```

Sin editar nada más, `.env` deja la API lista para desarrollo local: usa
una base de datos nueva en `data/api_desidia.db` y apunta al ambiente de
pruebas real de Helena (`https://www.medellin.gov.co/test`).

Para producción en el equipo de un abogado, edita `.env` y apunta `DB_PATH`
al archivo real que usa Control Desidia:

```
DB_PATH=C:\RPA\Inventario\gestion_juridica.db
```

**Esa base de datos es compartida con Desidia** — la API le agrega sus 6
tablas nuevas al mismo archivo, sin tocar las que Desidia ya usaba. No crear
un archivo separado para la API en producción.

```powershell
# 5. Crear/actualizar el esquema de la base de datos
alembic upgrade head
```

Esto aplica todas las migraciones pendientes — en una base de datos nueva,
crea las 6 tablas del esquema reestructurado; en una base de datos que ya
las tiene, no hace nada (es seguro correrlo de nuevo).

## Correr la API en desarrollo

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`--reload` recarga el proceso automáticamente cuando cambias código — úsalo
solo en desarrollo, nunca en producción.

## Verificar que la instalación quedó bien

```powershell
curl http://127.0.0.1:8000/health
```

Debe responder:

```json
{"status":"ok","version":"0.1.0","helena_base_url":"https://www.medellin.gov.co/test"}
```

Abre `http://127.0.0.1:8000/docs` para explorar todos los endpoints con
Swagger UI.

Corre la suite de tests para confirmar que todo el código funciona en tu
entorno:

```powershell
pytest -m "not real" --cov=app --cov-report=term-missing
```

Deberías ver todos los tests en verde y una cobertura sobre `app/` cercana
al 90%. Los tests marcados `real` (que llaman a Helena de verdad) se
excluyen aquí a propósito — ver la sección siguiente.

## Problemas comunes al arrancar

**`[WinError 10013]` o `[WinError 10048]` al correr `uvicorn`** — el puerto
8000 ya está siendo usado por otra instancia de la API (por ejemplo, una
sesión de `uvicorn --reload` que quedó corriendo en otra terminal). No es un
problema de permisos: es un choque de puerto. Dos formas de resolverlo:

```powershell
# Opción A: encontrar y detener el proceso que ya tiene el puerto 8000
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
Stop-Process -Id <el_numero_que_muestra_el_comando_anterior>

# Opción B: correr esta instancia en otro puerto mientras tanto
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

**`ModuleNotFoundError` al correr cualquier comando** — el entorno virtual
no está activado. Corre `.\.venv\Scripts\Activate.ps1` (deberías ver
`(.venv)` al inicio de la línea de comandos) antes de repetir el comando.

**`alembic upgrade head` falla con `table ... already exists`** — casi
siempre significa que estás aplicando el esquema nuevo sobre un archivo que
ya tiene una tabla con ese nombre (por ejemplo, una tabla legada de Desidia
con un nombre que solo difiere en mayúsculas/minúsculas — SQLite no las
distingue). No sigas insistiendo: revisa qué tabla colisiona antes de
continuar, y nunca corras esto por primera vez directo sobre un archivo con
datos reales sin haberlo ensayado antes sobre una copia.

## Probar con credenciales reales de Helena

Dos flujos distintos usan credenciales de Helena, y no hay que confundirlos:

**1. Flujo de un usuario final (Desidia)** — no requiere ninguna
configuración previa. Cualquiera con credenciales de red (UME) válidas
contra el ambiente de pruebas puede iniciar sesión y sincronizar:

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/auth/login `
  -H "X-Desidia-Client: control-desidia" `
  -H "Content-Type: application/json" `
  -d '{"usuario": "tu-usuario", "password": "tu-contraseña"}'

curl -X POST http://127.0.0.1:8000/api/v1/sabana/sync `
  -H "X-Desidia-Client: control-desidia" `
  -H "Content-Type: application/json" `
  -d '{"cedula_abogado": "1234567890"}'
```

Las credenciales usadas en el login **nunca se guardan en disco** — viven
solo en memoria mientras el proceso de la API sigue corriendo.

**2. Tests automatizados (`@pytest.mark.real`)** — estos tests ejercitan
la API contra Helena real para detectar si el contrato cambió. Necesitan
credenciales guardadas localmente en el keyring del sistema operativo, una
sola vez:

```powershell
python scripts\setup_credentials.py
```

Sin esto, esos tests se saltan limpio (no fallan, no bloquean el resto de
la suite). Para correr solo esos:

```powershell
pytest tests/e2e -m real -v
```

## Prueba de fuego: resincronizar desde cero

Sirve para demostrar, de forma creíble y verificable, que la sincronización
con Helena real repuebla la base de datos desde cero — tal como la vería un
equipo nuevo en su primera sincronización.

### 2.1 Comando de limpieza

Script: [`scripts/reset_helena_tables.py`](../scripts/reset_helena_tables.py).

```powershell
# Preview (no cambia nada)
python scripts\reset_helena_tables.py [--db-path RUTA]

# Borrado real
python scripts\reset_helena_tables.py --confirm [--db-path RUTA] [--skip-backup]
```

| Parámetro | Efecto |
|---|---|
| *(sin flags)* | Modo preview — cuenta y muestra las filas actuales de las 6 tablas, no borra nada. Es el comportamiento por defecto, a propósito. |
| `--confirm` | Ejecuta el borrado real. Sin este flag, el script nunca modifica datos. |
| `--db-path RUTA` | Base de datos a limpiar. Por defecto usa `DB_PATH` de `.env` (normalmente `gestion_juridica.db`, la real). |
| `--skip-backup` | Salta el backup automático previo al borrado. **No recomendado** — solo para casos donde ya tienes un backup fresco por otro medio. |

**Entorno donde se ejecuta:** exclusivamente **local, a mano, en la máquina de un abogado o de desarrollo** — igual que el resto de este runbook. Este proyecto no tiene ambiente de staging separado; "producción" es cada equipo individual corriendo su propia instancia de la API contra su propio `gestion_juridica.db`. **Nunca** se corre en CI (no está en `.github/workflows/ci.yml`, y no debería agregarse — el CI corre contra bases de datos efímeras propias, no contra datos reales).

**Precondiciones y advertencias:**

- Entorno virtual activado (`.\.venv\Scripts\Activate.ps1`) — el script importa `app.config`.
- **Corre siempre el preview primero** (sin `--confirm`) para confirmar que apuntas al archivo correcto antes de borrar nada.
- Recomendado cerrar Control Desidia mientras corres `--confirm` — SQLite en modo WAL tolera lectura/escritura concurrente, pero evitas cualquier condición de carrera entre el backup y el borrado.
- Sobre el archivo real (`C:\RPA\Inventario\gestion_juridica.db`), esto borra **datos de producción reales** de la Subsecretaría de Defensa. El backup automático (a menos que uses `--skip-backup`) es la red de seguridad — verifica que se creó antes de seguir.

### 2.2 Estado de la base tras la limpieza

**Se eliminan** (filas, no las tablas ni su schema) — únicamente las 6 tablas que esta API introdujo:

| Tabla eliminada | Contenido que se pierde |
|---|---|
| `procesos` | Todos los procesos judiciales sincronizados |
| `asignaciones` | Todo el histórico de qué abogado tuvo cada proceso |
| `documentos` | Todos los documentos asociados a procesos |
| `sync_jobs` | El historial de sincronizaciones ejecutadas |
| `audit_log` | El historial de auditoría de accesos (Ley 1581) |
| `abogados_helena` | El catálogo de abogados de esta API |

**Permanecen intactas** (nunca se tocan):

- **Las 14 tablas legadas de Control Desidia** (`Abogados`, `Helena`, `Data_Proceso`, `Expediente_Helena`, `Apoderados`, `Instancias`, `Actuaciones`, `Sentencias`, `G_Novedades`, `G_Actuaciones`, `TablaFestivos`, `TablaDiaHabil`, `Folder`, `current_user`). Razón: pertenecen a flujos fuera del alcance de esta API — actuaciones judiciales (vienen de SAMAI/Rama Judicial, no de Helena), sentencias por correo (Outlook), y el fallback legado que usa Control Desidia mientras un abogado no se ha sincronizado todavía. Ver [Fuera de alcance](../README.md#fuera-de-alcance-a-propósito).
- **La tabla `alembic_version`**, que registra el estado de las migraciones — el schema (las columnas, índices y FKs de las 6 tablas) no se altera, solo su contenido.

### 2.3 Flujo de sincronización de procesos por abogado

Cada vez que se sincroniza un abogado (`POST /api/v1/sabana/sync`), el
[`ProcesoRepository`](../app/infrastructure/persistence/repositories/proceso_repository.py)
clasifica cada proceso recibido de Helena en una de dos categorías, según si
ya existía una fila con el mismo `id_helena` (o el mismo `numero_proceso`,
como respaldo — ver RN-05):

- **Nuevo** (`procesos_nuevos`): no existía ninguna fila previa para ese
  proceso — se inserta.
- **Actualizado** (`procesos_actualizados`): ya existía una fila — se
  sobreescribe con los datos frescos de Helena (`UPSERT`).

> **Nota honesta:** el sistema **no** distingue "actualizado con cambios
> reales" de "actualizado sin cambios" — el UPSERT siempre reescribe la fila
> completa, sin comparar campo por campo contra el valor anterior. Un
> proceso que ya existía y no cambió nada en Helena igual cuenta como
> "actualizado", no como una tercera categoría de "sin cambios". Esto es
> intencional (más simple, e idempotente de todas formas — correr el mismo
> sync dos veces dejan la base en el mismo estado final), pero es una
> limitación real de los contadores, no un tercer estado que exista hoy en
> el código.

**Evidencia real de esta sesión** (conteos antes/después, verificados
directamente contra `gestion_juridica.db`):

| Momento | `procesos` en la base |
|---|---|
| Antes del reset | 8.148 |
| Después de `--confirm` (base vacía) | 0 |
| Después de sincronizar la cédula `71632720` (Gómez Ayala) | 724 |

Como la base estaba en `0` antes de esa sincronización, los 724 procesos que
aparecieron son necesariamente `procesos_nuevos` — no puede haber
"actualizados" cuando no existía nada antes. Esa es la prueba concreta de
que el flujo repobló desde cero.

Después del borrado, corre una sincronización real para repoblar y verificar
en vivo:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/login" -Method Post -Headers @{"X-Desidia-Client"="control-desidia"} -ContentType "application/json" -Body '{"usuario": "tu-usuario", "password": "tu-contraseña"}'

Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/sabana/sync" -Method Post -Headers @{"X-Desidia-Client"="control-desidia"} -ContentType "application/json" -Body '{"cedula_abogado": "1234567890"}'
```

La respuesta debe traer `procesos_nuevos` igual a `procesos_recibidos` (todo
es nuevo, porque la base estaba vacía) — esa igualdad es en sí misma la
prueba de que el flujo repobló desde cero correctamente. Si corres el mismo
comando una segunda vez sin haber vaciado la base, ahora deberías ver
`procesos_actualizados` igual a `procesos_recibidos` y `procesos_nuevos` en
`0` — la misma llamada, clasificada distinto según el estado previo de la
base. Si además abres Control Desidia y refrescas, deberías ver los mismos
procesos aparecer ahí, confirmando el camino completo Helena → esta API →
Desidia.

Si algo sale mal, el backup creado en el paso de `--confirm` permite
restaurar el estado anterior copiándolo de vuelta sobre
`gestion_juridica.db` (con la API y Desidia cerrados).

## Arrancar la API en producción (equipo de un abogado)

Se integra al lanzador de Control Desidia (`Iniciar_ControlDesidia.bat` o
equivalente). Ejemplo de línea a agregar antes de lanzar Desidia:

```bat
start /B uvicorn app.main:app --host 127.0.0.1 --port 8000
python main2.py
```

`--reload` **no** debe usarse en producción (consume más recursos y no
aporta nada sin edición de código en vivo).

## Detener la API

`Ctrl+C` en la consola donde corre `uvicorn`. Si quedó corriendo en segundo
plano y no tienes la consola a mano:

```powershell
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
```

El comando anterior imprime un número de proceso (PID). Reemplázalo en el
siguiente comando y ejecútalo:

```powershell
Stop-Process -Id <PID_que_te_mostró_el_comando_anterior>
```

## Ver logs en vivo

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8000 > logs\api.log 2>&1
Get-Content logs\api.log -Wait -Tail 20
```

## Migraciones de base de datos

```powershell
# Aplicar migraciones pendientes
alembic upgrade head

# Ver historial completo
alembic history --verbose

# Ver en qué revisión está la base de datos actual
alembic current

# Revertir la última migración
alembic downgrade -1

# Generar una migración nueva a partir de cambios en models.py
alembic revision --autogenerate -m "descripcion clara y corta"
```

**Antes de aplicar una migración nueva sobre una base de datos con datos
reales:** haz un backup (ver más abajo), y si la migración crea una tabla,
confirma que su nombre no colisiona con ninguna tabla que Desidia ya tenga
— SQLite compara nombres de tabla sin distinguir mayúsculas de minúsculas,
así que `mitabla` y `MiTabla` son el mismo nombre para el motor. Ya pasó
una vez (ver la migración que renombra `abogados` a `abogados_helena`).

## Header `X-Desidia-Client` — troubleshooting

Todo endpoint bajo `/api/v1/*` exige el header `X-Desidia-Client` (`/health`
queda exento). Hay dos configuraciones **independientes** que deben
coincidir:

| Lado | Archivo | Clave |
|---|---|---|
| Esta API | `.env` | `ALLOWED_CLIENT` (por defecto `control-desidia`) |
| Control Desidia | `config.ini`, sección `[api]` | `client_header` (por defecto `control-desidia`) |

Nada las sincroniza automáticamente — son archivos separados en carpetas
distintas. Si quedan desalineadas, Desidia empieza a recibir
`403 CLIENTE_NO_AUTORIZADO` en todo, y el único síntoma visible suele ser
que Desidia deja de traer datos frescos (cae a su fallback SQL local, que
sigue funcionando pero sin sincronizar).

**Diagnóstico rápido:**

```powershell
# 1. Confirmar que el problema es el header (no otra cosa)
curl http://127.0.0.1:8000/api/v1/auth/status -H "X-Desidia-Client: control-desidia"
# Si esto responde 200 pero Desidia igual falla, el config.ini de Desidia
# tiene un valor de client_header distinto al ALLOWED_CLIENT configurado aquí.

# 2. Comparar el valor configurado en cada lado
Get-Content C:\RPA\Inventario\config.ini | Select-String "client_header"
python -c "from app.config import get_settings; print(get_settings().allowed_client)"
```

Los rechazos quedan además registrados en la tabla `audit_log` con
`resultado='error'`.

## Backup de la base de datos

**No copiar el archivo `.db` directamente mientras la API o Desidia están
corriendo** — SQLite en modo WAL puede tener escrituras pendientes en un
archivo `-wal` aparte que un copy simple no captura de forma consistente.
Usa la API de backup nativa de SQLite, que sí produce una copia consistente
incluso con el archivo en uso.

Guarda esto como `backup_bd.py` en la raíz del proyecto:

```python
import sqlite3
from datetime import datetime

ORIGEN = r"C:\RPA\Inventario\gestion_juridica.db"  # ajusta si tu ruta es otra
destino = f"backup_{datetime.now():%Y%m%d_%H%M%S}.db"

origen_con = sqlite3.connect(ORIGEN)
destino_con = sqlite3.connect(destino)
origen_con.backup(destino_con)
origen_con.close()
destino_con.close()

print(f"Backup creado: {destino}")
```

Y corre:

```powershell
python backup_bd.py
```

## Contactos ante incidencias

| Situación | Contacto |
|---|---|
| La API no arranca / error de código | Miguel Villegas (mentor técnico) |
| Helena no responde / error de autenticación contra Helena | Erik Neftali Ruiz (Centro de Competencias) |
| Preguntas de arquitectura o diseño | Fabián Alexander Zapata |
| Autorizaciones y permisos | Reinaldo Villarreal |
