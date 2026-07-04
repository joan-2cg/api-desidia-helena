# API de Integración Desidia ↔ Helena

> **Anti-Corruption Layer** entre el portal **Helena** (SAP NetWeaver) y **Control Desidia** (aplicación de escritorio PySide6).
> Subsecretaría de Defensa · Alcaldía de Medellín · julio 2026.

![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688.svg)
![Architecture](https://img.shields.io/badge/architecture-Clean%20%2B%20ACL-6f42c1.svg)
![Status](https://img.shields.io/badge/status-en%20desarrollo-orange.svg)

---

## Tabla de contenido

- [Por qué existe este proyecto](#por-qué-existe-este-proyecto)
- [Analogía para entender el rol de la API](#analogía-para-entender-el-rol-de-la-api)
- [Diagrama de contexto](#diagrama-de-contexto)
- [Decisiones firmes](#decisiones-firmes)
- [Requisitos técnicos](#requisitos-técnicos)
- [Quick start](#quick-start)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Comandos frecuentes](#comandos-frecuentes)
- [Casos de uso soportados](#casos-de-uso-soportados)
- [Fuera de alcance V1](#fuera-de-alcance-v1)
- [Roadmap](#roadmap-2-al-8-de-julio-de-2026)
- [Documentos de referencia](#documentos-de-referencia)
- [Trabajo con Claude Code](#trabajo-con-claude-code)
- [Cómo contribuir](#cómo-contribuir)
- [Equipo](#equipo)
- [Licencia](#licencia)

---

## Por qué existe este proyecto

Hoy Control Desidia se conecta al portal **Helena** abriendo un Chrome con Playwright, inyectando el login del usuario final (SAP NetWeaver Portal) y navegando programáticamente los iView del portal para extraer JSON. Este mecanismo tiene tres problemas de fondo:

1. **Riesgo de seguridad.** Las credenciales del usuario final viajan por un canal no controlado y quedan en memoria del proceso Playwright durante toda la sesión. Va contra las políticas de la Subsecretaría.
2. **Fragilidad.** Cualquier cambio en el HTML/JS del portal Helena rompe el scraping. Desidia depende de la estabilidad del frontend de un producto externo.
3. **Falta de trazabilidad.** No hay una capa de auditoría que registre quién consulta qué proceso y cuándo — un requerimiento derivado de la Ley 1581 de 2012 (Habeas Data).

La reunión del **2 de julio de 2026** definió la solución: el equipo de Helena (Erik Neftali Ruiz) expone **dos servicios REST autenticados**, y del lado Desidia se construye esta **API intermedia** que los consume, transforma la estructura de Helena a la estructura interna de Desidia y persiste en SQLite. La conexión Playwright desaparece.

## Analogía para entender el rol de la API

Piensa en Helena como el **archivo central de una notaría**: ahí vive la verdad de cada expediente. Desidia hoy actúa como un asistente que entra físicamente al archivo, con las llaves prestadas del jefe, a fotocopiar documentos. Lo que decidió la reunión es **poner una ventanilla oficial (los dos servicios REST) en el archivo**. Este proyecto es la **plomería entre esa ventanilla y Desidia**: recibe formularios en el idioma de Desidia, los traduce al idioma de Helena y devuelve la respuesta traducida.

## Diagrama de contexto

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     Equipo del abogado / técnico                         │
│                                                                          │
│  ┌───────────────┐        ┌──────────────────────────┐                   │
│  │  Desidia UI   │ HTTP   │  API Integración         │                   │
│  │  (PySide6)    │───────►│  (FastAPI, localhost)    │                   │
│  │  main2.py     │localhost                          │                   │
│  └───────────────┘        │  ┌────────────────────┐  │                   │
│                            │  │ SQLite (WAL)       │  │                   │
│                            │  │ gestion_juridica   │  │                   │
│                            │  └────────────────────┘  │                   │
│                            └──────────┬───────────────┘                   │
└────────────────────────────────────────┼─────────────────────────────────┘
                                         │ HTTPS + Basic Auth
                                         ▼
                            ┌──────────────────────────┐
                            │  Servicios REST Helena   │
                            │  (dos endpoints Erik)    │
                            │  www.medellin.gov.co/... │
                            └──────────────────────────┘
```

Puntos clave del diagrama:

- **Desidia ↔ API Integración** usan `localhost` sin autenticación adicional. Superficie de ataque cero desde red externa.
- **API Integración ↔ Helena** usan HTTPS público con Basic Auth. Es el único canal que sale del equipo.
- La **BD SQLite es compartida** entre Desidia y la API. Se reestructura en este proyecto sin dejar de servir a Desidia (ver `docs/architecture.md`).
- **Playwright desaparece** por completo del flujo.

Diagrama detallado en `docs/architecture.md` (niveles C4 de contexto, contenedor y componente).

## Decisiones firmes

Estas doce decisiones son línea base del proyecto y fueron tomadas o confirmadas en la reunión del 2 de julio de 2026. Cambiarlas requiere un nuevo Architecture Decision Record en `docs/adr/`:

| # | Decisión | Justificación / cita |
|---|---|---|
| D-01 | Stack: FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + Alembic + httpx + tenacity + keyring + structlog | Coincide con el ecosistema Python del RPA existente y con la experiencia FastAPI del desarrollador |
| D-02 | BD: SQLite (WAL) con schema nuevo relacional. Alembic para migraciones. Preparada para migrar a Postgres cambiando `DATABASE_URL` | Plazo agresivo, cero infraestructura, `config.ini` del RPA ya tiene stub Postgres |
| D-03 | Arquitectura: Clean Architecture (Domain → Application → Infrastructure/Interfaces) + Anti-Corruption Layer sobre Helena | Aísla cambios de Helena. Facilita testear con mocks. Recomendación de Fabián (17:27) |
| D-04 | Auth outbound (a Helena): Basic Auth por request en header. Credenciales en `keyring` de Windows | Erik y Fabián, 33:17 y 39:19. Documentado como deuda técnica temporal |
| D-05 | Auth inbound (desde Desidia): ninguna (localhost) + header `X-Desidia-Client` para trazabilidad | Bind a 127.0.0.1 elimina superficie externa |
| D-06 | Despliegue: local por equipo. Se integra a `Iniciar_ControlDesidia.bat` | Evita problema de VLAN / IP dinámica mencionado por Erik (38:08) |
| D-07 | Sincronización: bootstrap full inicial + incrementales por `fecha_asignacion` | Erik 42:56 + Miguel 44:29 |
| D-08 | Sólo procesos "en gestión" en V1. Finalizados quedan fuera | Miguel 44:04 |
| D-09 | Cédula del abogado es la llave estable, no el nombre | Erik 42:56 (regla de negocio RN-06) |
| D-10 | SAMAI queda fuera del alcance. Sentencias por correo (Outlook) también | Erik 29:02 y Miguel 26:01 |
| D-11 | Escritura Desidia → Helena queda para V2 | Erik 26:37 |
| D-12 | La reestructuración de la BD vive en Desidia (misma `gestion_juridica.db`). No hay BD separada para la API | Erik 21:13 + Miguel 20:44 |

Fuente: transcripción reunión 2 jul 2026 (20:07, 1h 0m 58s) en `docs/reference/`.

## Requisitos técnicos

| Componente | Versión | Notas |
|---|---|---|
| Python | 3.13.x | 3.14 tiene wheels incompletos en el ecosistema Pydantic al día de hoy |
| git | 2.x | Ver `CONTRIBUTING.md` para el flujo |
| Sistema operativo | Windows 10/11, macOS, Linux | Desidia es Windows; el CI puede ser cualquiera |
| Espacio en disco | ~500 MB (venv + BD dev) | La BD real de producción (`gestion_juridica.db`) ocupa ~432 MB |
| Memoria | 512 MB libres | Uvicorn + workers cargan cómodamente en menos |

## Quick start

```powershell
# Clonar
git clone https://github.com/<tu-usuario>/api-desidia-helena.git
cd api-desidia-helena

# Entorno virtual
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Dependencias (incluye herramientas de dev)
python -m pip install --upgrade pip
pip install -e ".[dev]"

# Configuración local
Copy-Item .env.example .env
# Edita .env si es necesario (por defecto usa data/api_desidia.db)

# Aplicar migraciones (crea la BD nueva)
alembic upgrade head

# Correr la API en modo desarrollo (recarga en caliente)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Abre `http://127.0.0.1:8000/docs` para ver Swagger UI con los endpoints.

Prueba end-to-end con el `FakeHelenaGateway` (sin depender de Erik):

```powershell
curl http://127.0.0.1:8000/api/v1/expediente/NP-DEMO-001
```

Debe devolver un JSON con el proceso demo (Ana María Pérez López, un apoderado, un documento).

## Estructura del proyecto

```
api_desidia_helena/
├── app/                                    # Código de la aplicación
│   ├── main.py                             # Entry point FastAPI
│   ├── config.py                           # Settings (Pydantic Settings)
│   ├── domain/                             # Capa de dominio (pura)
│   │   ├── entities/                       # Dataclasses inmutables
│   │   ├── ports/                          # Protocols (interfaces)
│   │   ├── rules/                          # Reglas de negocio puras
│   │   └── exceptions.py                   # Excepciones tipadas
│   ├── application/                        # Capa de aplicación
│   │   └── use_cases/                      # Un use case = una operación
│   ├── infrastructure/                     # Capa de infraestructura
│   │   ├── helena/                         # Cliente HTTP y adapters
│   │   ├── persistence/                    # SQLAlchemy + Alembic
│   │   └── auth/                           # Credenciales keyring
│   ├── interfaces/                         # Capa de entrada (adapters)
│   │   └── http/                           # FastAPI routers y schemas
│   └── shared/                             # Utilidades transversales
├── tests/
│   ├── unit/                               # Dominio + aplicación (puros)
│   ├── integration/                        # Repositorios + gateway
│   └── e2e/                                # Endpoints HTTP end-to-end
├── docs/
│   ├── architecture.md                     # C4 + patrones
│   ├── glossary.md                         # Términos del dominio
│   ├── runbook.md                          # Operación día a día
│   ├── diario.md                           # Bitácora del proyecto
│   ├── adr/                                # Architecture Decision Records
│   └── reference/                          # Documentos base (docx, xlsx, md)
├── scripts/
│   ├── setup_credentials.py                # Guardar credenciales Helena en keyring
│   └── migrate_legacy_data.py              # Traspasar BD vieja → nueva
├── .claude/                                # Contexto para Claude Code
│   ├── commands/                           # Slash commands
│   └── settings.json                       # Permisos preautorizados
├── CLAUDE.md                               # Brief que Claude Code lee al arrancar
├── CONTRIBUTING.md                         # Cómo aportar código
├── LICENSE                                 # Licencia
├── README.md                               # Este archivo
├── pyproject.toml                          # Dependencias + configuración de tooling
├── alembic.ini                             # Configuración de migraciones
└── .env.example                            # Plantilla de configuración
```

Cada carpeta bajo `app/` tiene un `CLAUDE.md` local que explica las reglas específicas de esa capa. Por ejemplo, `app/domain/CLAUDE.md` prohíbe imports desde infrastructure/interfaces (dependency inversion).

## Comandos frecuentes

```powershell
# --- Correr ---
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# --- Tests ---
pytest -v                                     # todos los tests
pytest tests/unit -v                          # sólo unitarios
pytest tests/e2e -v                           # sólo end-to-end
pytest --cov=app --cov-report=term-missing    # con cobertura

# --- Calidad de código ---
ruff check app tests --fix                    # linter + auto-fix
black app tests                               # formateo
mypy app                                      # type-check estricto

# --- Migraciones de BD ---
alembic revision --autogenerate -m "descripcion"
alembic upgrade head
alembic downgrade -1
alembic history

# --- Git flow ---
git checkout -b feat/nombre-descriptivo
git add -p
git commit -m "feat(scope): mensaje"           # Conventional Commits
git push -u origin feat/nombre-descriptivo

# --- Credenciales Helena (una sola vez por equipo) ---
python scripts/setup_credentials.py
```

## Casos de uso soportados

### CU-01 — Consultar un expediente por ID de proceso

**Endpoint:** `GET /api/v1/expediente/{numero_proceso}`

Cuando el abogado hace clic en un proceso en Desidia, la UI llama a este endpoint. La API consulta Helena, transforma la respuesta, guarda en SQLite y devuelve el JSON limpio con los apoderados y documentos embebidos.

Requisitos que satisface: RF-01. Fuente: reunión 40:19 (Erik).

### CU-02 — Sincronizar la sábana de procesos de un abogado

**Endpoint:** `POST /api/v1/sabana/sync`

**Body:** `{"cedula_abogado": "...", "fecha_desde": "...", "fecha_hasta": "..."}`

Trae los procesos asignados a un abogado en un rango de fechas (opcional). Sin rango = sábana histórica completa. Con rango = solo procesos con `fecha_asignacion` en el intervalo. Idempotente por diseño (upsert).

Requisitos que satisface: RF-02, RF-03, RF-04, RF-06. Fuente: reunión 42:56 – 45:56 (Erik + Miguel).

### CU-03 — Carga inicial (bootstrap)

**Endpoint:** `POST /api/v1/sabana/bootstrap` (⏳ pendiente Día 5 del roadmap)

Primera vez que un abogado se onboarda: baja toda su sábana histórica con streaming SSE de progreso. Chunks de 500 procesos, patrón heredado del `Update_Helena_API.py` v3.

Detalle completo de contratos en `docs/reference/Diseno_API_Integracion_Helena_Desidia.md` §1.

## Fuera de alcance V1

Estas responsabilidades **no** están en este proyecto y **no** deben acumularse aquí:

- **SAMAI** (Consejo de Estado). La fuente real de las actuaciones es la Rama Judicial. Desidia sigue con su flujo actual (scraping).
- **Sentencias vía correo (Outlook).** Automatización separada de correos alimenta la tabla `Sentencias`.
- **Escritura Desidia → Helena.** V2. Sólo se enunció el principio (Erik/Fabián: "rigor total en la estructura"), no se diseñó.
- **`TablaDiaHabil` y `TablaFestivos`.** Erik reconoció desconocer su origen. Pendiente decidir con Miguel.
- **Absorción de Desidia dentro de Helena.** Es la visión a largo plazo (Rey, 08:41). Fuera del scope de esta versión.
- **Migración a PostgreSQL.** El diseño lo permite (cambio de `DATABASE_URL`), pero no se ejecuta en este ciclo.

## Roadmap (2 al 8 de julio de 2026)

| Día | Fecha | Foco | Entregable |
|---|---|---|---|
| 0 | Jue 2 jul | Setup + scaffold | Proyecto arranca, `/health` responde |
| 1 | Vie 3 jul | Dominio + aplicación con mocks | ≥11 tests verdes con `FakeHelenaGateway` |
| 2 | Sab 4 jul | Persistencia + migración legacy | Alembic aplica schema nuevo, script traspasa datos viejos |
| 3 | Dom 5 jul | HTTP + auth + errores + observabilidad | Middleware audit_log, exception handlers, redacción PII |
| 4 | Lun 6 jul | Cliente real hacia Helena | `HelenaHttpGateway` mapea el contrato real de Erik |
| 5 | Mar 7 jul | Bootstrap SSE + integración con Desidia | `main2.py` consume la API en el path del expediente |
| 6 | Mié 8 jul | Pruebas finales + handoff | Suite verde, cobertura >70%, sesión con Miguel, runbook |

Detalle día por día en `docs/reference/Diseno_API_Integracion_Helena_Desidia.md` §Fase 5.

## Documentos de referencia

- `docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx` — Análisis funcional/técnico oficial en 12 secciones (objetivo, alcance, RF, RNF, reglas, actores, flujos, riesgos, recomendaciones).
- `docs/reference/Diseno_API_Integracion_Helena_Desidia.md` — Diseño técnico detallado: contratos exactos, schema SQLAlchemy, seguridad, tests, roadmap.
- `docs/reference/Diccionario_Datos_Control_Desidia.xlsx` — Diccionario de datos en 10 hojas: tablas, columnas, índices, calidad de datos, campos sensibles.
- `docs/architecture.md` — Vista C4 (contexto, contenedor, componente) y patrones aplicados.
- `docs/glossary.md` — Glosario de términos del dominio jurídico + técnicos.
- `docs/adr/` — Architecture Decision Records numerados.
- `docs/diario.md` — Bitácora día por día con lo hecho, pendiente y bloqueadores.
- `docs/runbook.md` — Operación en producción y troubleshooting.

## Trabajo con Claude Code

Este repositorio está preparado para trabajar con Claude Code:

- **`CLAUDE.md`** en la raíz se carga automáticamente al arrancar `claude` en la carpeta. Contiene el brief del proyecto (decisiones firmes, actores, roadmap, reglas de negocio, cosas que NO hacer).
- **`app/*/CLAUDE.md`** brief local por capa. Cada capa dice sus propias reglas de dependencia y patrones.
- **`.claude/commands/`** slash commands: `/roadmap`, `/next`, `/preguntas-abiertas`, `/adr-nuevo "titulo"`, `/test`, `/diario`.
- **`.claude/settings.json`** preautoriza los comandos frecuentes (`pytest`, `alembic`, `uvicorn`, `git status/diff/log/add/commit`).

Uso desde VS Code:

```powershell
npm install -g @anthropic-ai/claude-code   # una vez
cd api-desidia-helena
claude                                       # arranca leyendo CLAUDE.md
```

Primer prompt para verificar que cargó todo: *"¿Cuál es la siguiente tarea que debo tomar según el roadmap y qué archivos toco primero?"*. Si menciona Helena, Miguel, Basic Auth, Clean Architecture — funciona.

## Cómo contribuir

Ver `CONTRIBUTING.md`. Resumen: feature branches desde `main`, PR review de Miguel, Conventional Commits, pre-commit hooks corren `ruff` + `black` + `mypy`, cobertura mínima ≥50% global.

## Equipo

- **Joan Sebastián Cárdenas Gutiérrez** — desarrollo principal
- **Miguel Villegas Agudelo** — mentoría técnica y revisión (no co-desarrolla; guía por PR)
- **Erik Neftali Ruiz** — proveedor de los servicios REST del lado Helena (Centro de Competencias)
- **Fabián Alexander Zapata** — arquitecto de referencia
- **Reinaldo Villarreal (Rey)** — sponsor / jefe funcional
- **Leidy (Analítica Secretaría General)** — PM y coordinadora

## Licencia

Ver `LICENSE`. Este código pertenece a la Subsecretaría de Defensa de la Alcaldía de Medellín y se distribuye bajo licencia interna. Contactar a los autores para uso externo.

---

*README versión 2.0 · Actualizado 3 jul 2026 · Si algo aquí quedó desactualizado, un PR en `docs:` es bienvenido.*
