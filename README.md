# API de Integración Desidia ↔ Helena

> **Anti-Corruption Layer** entre el portal jurídico **Helena** (SAP NetWeaver, Alcaldía de Medellín) y **Control Desidia** (aplicación de escritorio PySide6 usada por el equipo de abogados con tercería de la Subsecretaría de Defensa).

![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688.svg)
![Architecture](https://img.shields.io/badge/architecture-Clean%20%2B%20ACL-6f42c1.svg)
![CI](https://github.com/joan-2cg/api-desidia-helena/actions/workflows/ci.yml/badge.svg)
![Status](https://img.shields.io/badge/status-MVP%20funcional-brightgreen.svg)

---

## Tabla de contenido

- [Qué es esta API](#qué-es-esta-api)
- [El problema que resuelve](#el-problema-que-resuelve)
- [Cómo funciona](#cómo-funciona)
  - [Diagrama de contexto](#diagrama-de-contexto)
  - [Capas internas](#capas-internas)
  - [Modelo de datos](#modelo-de-datos)
- [Qué se logró (estado del MVP)](#qué-se-logró-estado-del-mvp)
- [Endpoints](#endpoints)
- [Requisitos técnicos](#requisitos-técnicos)
- [Instalación y ejecución](docs/runbook.md) — guía completa en `docs/runbook.md`
- [Prueba de fuego: resincronizar desde cero](docs/runbook.md#prueba-de-fuego-resincronizar-desde-cero) — limpiar y repoblar la base para demostrar el flujo completo
- [Estructura del proyecto](#estructura-del-proyecto)
- [Integración con Control Desidia](#integración-con-control-desidia)
- [Decisiones de diseño](#decisiones-de-diseño)
- [Alcance de este MVP](#alcance-de-este-mvp)
- [Fuera de alcance (a propósito)](#fuera-de-alcance-a-propósito)
- [Calidad y CI](#calidad-y-ci)
- [Documentación adicional](#documentación-adicional)
- [Cómo contribuir](#cómo-contribuir)
- [Equipo](#equipo)
- [Licencia](#licencia)

---

## Qué es esta API

`api-desidia-helena` es un servicio **FastAPI** que corre localmente
(`127.0.0.1:8000`) en el equipo de cada abogado. Se sitúa entre **Control
Desidia** (la aplicación de escritorio que usan los abogados a diario) y
**Helena** (el portal jurídico oficial de la Alcaldía, que es la fuente de
verdad de los procesos judiciales). Consume dos servicios REST reales que
expone Helena, traduce su estructura de datos a la que Desidia entiende, y
persiste el resultado en la misma base de datos SQLite que Desidia ya usa.

En una frase: **es el traductor y la puerta de entrada segura entre Desidia
y Helena**, para que Desidia deje de acceder a Helena por medios inseguros.

## El problema que resuelve

Antes de esta API, Desidia obtenía datos de Helena abriendo un navegador
Chrome controlado por Playwright, inyectando las credenciales del usuario
final en el portal, y extrayendo información navegando la interfaz web como
si fuera una persona. Esto traía tres problemas:

1. **Seguridad.** Las credenciales de red del usuario viajaban por un canal
   no controlado y quedaban expuestas en memoria durante toda la sesión de
   scraping.
2. **Fragilidad.** Cualquier cambio visual o estructural en el portal Helena
   rompía la extracción de datos, sin aviso previo.
3. **Sin trazabilidad.** No existía un registro de quién consultó qué
   proceso y cuándo — un requisito de la Ley 1581 de 2012 (Habeas Data) para
   el manejo de datos personales en procesos judiciales.

La solución: Helena expone ahora dos servicios REST autenticados, y esta API
es la capa intermedia del lado de Desidia que los consume, sin que Desidia
tenga que hablar HTTP con Helena directamente ni conocer su estructura
interna.

## Cómo funciona

### Diagrama de contexto

```
┌───────────────────────────────────────────────────────────────────────┐
│                    Equipo de un abogado (una máquina)                  │
│                                                                         │
│   ┌───────────────┐         ┌───────────────────────────┐              │
│   │ Control       │  HTTP   │ Esta API                  │              │
│   │ Desidia       │────────►│ (FastAPI, 127.0.0.1:8000) │              │
│   │ (PySide6)     │localhost│                           │              │
│   └───────────────┘         │  ┌─────────────────────┐  │              │
│                              │  │ SQLite (WAL)        │  │              │
│                              │  │ gestion_juridica.db │  │              │
│                              │  │ (compartida con     │  │              │
│                              │  │  Desidia)            │  │              │
│                              │  └─────────────────────┘  │              │
│                              └─────────────┬─────────────┘              │
└────────────────────────────────────────────┼────────────────────────────┘
                                              │ HTTPS + Basic Auth
                                              ▼
                              ┌───────────────────────────┐
                              │ Servicios REST de Helena  │
                              │ (portal SAP NetWeaver)    │
                              └───────────────────────────┘
```

Puntos clave:

- **Desidia ↔ esta API** usan `127.0.0.1` sin autenticación de red — cero
  superficie de ataque externa. Un header `X-Desidia-Client` obligatorio
  filtra clientes no reconocidos.
- **Esta API ↔ Helena** usa HTTPS con Basic Auth. Es el único canal que sale
  del equipo.
- La **base de datos SQLite es compartida** con Desidia — esta API le
  agrega 6 tablas nuevas al mismo archivo, sin tocar ni una fila de las
  tablas que Desidia ya usaba.
- El scraping con Playwright desaparece del flujo por completo.

### Capas internas

Arquitectura por capas (Clean Architecture), con dirección de dependencia
estricta:

```
interfaces  →  application  →  domain
                                   ↑
                         infrastructure
```

| Capa | Contiene | Regla dura |
|---|---|---|
| `app/domain/` | Entidades, reglas de negocio, puertos (interfaces) | No importa de ninguna otra capa |
| `app/application/` | Casos de uso — un archivo por operación | No importa de `infrastructure` ni `interfaces` |
| `app/infrastructure/` | Cliente HTTP hacia Helena, SQLAlchemy, caché de sesión | No importa de `application` ni `interfaces` |
| `app/interfaces/` | Routers y schemas de FastAPI | Punto de entrada HTTP |

Detalle completo con diagramas C4 en [`docs/architecture.md`](docs/architecture.md).

### Modelo de datos

Se agregan 6 tablas nuevas al archivo SQLite que ya usa Desidia, sin
modificar las que Desidia ya tenía:

| Tabla | Propósito |
|---|---|
| `abogados_helena` | Catálogo de abogados, cédula como llave primaria |
| `procesos` | Procesos judiciales — fusiona la información de Helena, ~39 campos del contrato real |
| `asignaciones` | Histórico de qué abogado tuvo cada proceso y cuándo |
| `documentos` | Documentos asociados a cada proceso, con enlace directo de descarga |
| `sync_jobs` | Trazabilidad de cada sincronización ejecutada |
| `audit_log` | Auditoría de accesos — qué se consultó, quién, cuándo (Ley 1581) |

> La tabla se llama `abogados_helena` y no `abogados` porque SQLite compara
> nombres de tabla sin distinguir mayúsculas/minúsculas, y colisionaba con
> la tabla `Abogados` que Desidia ya tenía en el mismo archivo. Ver la
> migración `fbd3111472e9` en `app/infrastructure/persistence/migrations/`.

Diagrama entidad-relación completo, campos nuevos/modificados con su
significado funcional, y qué tablas legadas se unificaron en cuáles nuevas:
[`docs/architecture.md` §5](docs/architecture.md#5-modelo-de-datos).

## Qué se logró (estado del MVP)

- ✅ **Los dos servicios REST de Helena** (procesos y documentos, por cédula
  de abogado) integrados end-to-end contra el ambiente de pruebas real de
  Helena — no contra datos simulados.
- ✅ **Login real**: valida usuario y contraseña de red contra Helena antes
  de aceptar la sesión. Las credenciales nunca se persisten — viven solo en
  memoria del proceso mientras la app está abierta.
- ✅ **Sincronización real reemplaza el scraping**: Desidia ya no abre un
  navegador para traer datos de Helena — llama a esta API, que llama a
  Helena por REST. Verificado en vivo desde la interfaz de Desidia contra
  el ambiente de pruebas real, trayendo cientos de procesos reales por
  abogado.
- ✅ **Migración de datos históricos**: el histórico de Desidia (miles de
  procesos, decenas de miles de asignaciones y documentos) se migró al
  esquema nuevo, filtrando solo los procesos activos, sin tocar ni una fila
  del esquema legado.
- ✅ **Auditoría y trazabilidad**: cada request queda registrado (endpoint,
  cliente, resultado, latencia), cumpliendo el requisito de la Ley 1581.
- ✅ **Idempotencia**: sincronizar dos veces el mismo abogado no duplica
  nada — se verifica con tests dedicados.
- ✅ **61 tests automatizados** (dominio, aplicación, integración y
  end-to-end), ~90% de cobertura sobre `app/`, `ruff` + `black` + `mypy
  --strict` limpios.
- ✅ **Integración CI**: cada push corre lint, formato, tipado y tests
  automáticamente (ver [Calidad y CI](#calidad-y-ci)).
- ⏳ Streaming de progreso (SSE) para la carga inicial masiva de un abogado
  nuevo — la carga en sí ya funciona, falta solo la barra de progreso
  visual.
- ⏳ Despliegue replicado en el resto de equipos del área — hoy validado
  end-to-end en un equipo, pendiente repetir el mismo procedimiento en los
  demás.

## Endpoints

### Servicios REST de Helena que esta API consume

Helena expone dos servicios REST propios (construidos por el equipo de
Helena, no por este proyecto). Esta API es su único consumidor del lado de
Desidia — ningún otro componente les habla directo. Ambos son de solo
lectura (`GET`), autenticados con `Authorization: Basic
base64(usuario:contraseña)` (credenciales de red del usuario final), y
filtran siempre por cédula del abogado — Helena no permite consultar por
número de proceso directamente.

| Servicio | Qué retorna |
|---|---|
| `GET .../api/helena/desidia/procesos?docabogado={cedula}` | Array JSON con todos los procesos activos ("en gestión") asignados a esa cédula: identificador estable, radicado, fechas de radicación/demanda/asignación, juzgado, tipo de proceso, rol, cuantía, secretaría, y los datos de la contraparte. |
| `GET .../api/helena/desidia/documentos/files?docabogado={cedula}` | Array JSON con los documentos asociados a cada proceso de esa cédula: identificador del proceso, radicado, y la lista de documentos con su tipo, nombre de archivo y URL directa de descarga. |

Estos dos servicios entregan datos "crudos" con el vocabulario propio de
Helena (nombres de campo en camelCase, IDs numéricos junto a su etiqueta
legible). El adapter interno de esta API (`app/infrastructure/helena/`)
traduce esa estructura al modelo que usa Desidia — ver
[Decisiones de diseño](#decisiones-de-diseño) y
[`docs/architecture.md`](docs/architecture.md) §4.1 (Anti-Corruption Layer).

### Endpoints propios de esta API

Todos bajo `/api/v1/`, excepto `/health`. Requieren el header
`X-Desidia-Client` en cada request (excepto `/health`), y algunos requieren
sesión iniciada (`POST /api/v1/auth/login`) porque llaman a Helena en vivo.

| Método | Ruta | Requiere sesión | Qué hace |
|---|---|---|---|
| `GET` | `/health` | No | Estado de la API y configuración activa (URL de Helena, versión) |
| `POST` | `/api/v1/auth/login` | — | Valida usuario/contraseña contra Helena real (llamando a `procesos` con esas credenciales) y, si son válidas, abre una sesión en memoria del proceso |
| `POST` | `/api/v1/auth/logout` | No | Cierra la sesión en memoria — el proceso deja de tener credenciales cacheadas |
| `GET` | `/api/v1/auth/status` | No | Consulta si hay una sesión activa y con qué usuario |
| `GET` | `/api/v1/expediente/{numero_proceso}` | No | Expediente completo de un proceso puntual — se sirve siempre desde la base de datos local ya sincronizada, nunca como proxy directo a Helena (Helena no permite consultar por número de proceso) |
| `POST` | `/api/v1/sabana/sync` | Sí | Trae en vivo de Helena todos los procesos y documentos de una cédula, los guarda (upsert idempotente) y devuelve un resumen. Acepta `fecha_desde`/`fecha_hasta` opcionales para filtrar por fecha de asignación del abogado |
| `GET` | `/api/v1/sabana` | No | Listado plano de todos los procesos que ya están sincronizados en la base local (de cualquier abogado), sin llamar a Helena |
| `GET` | `/api/v1/sync/status/{job_id}` | No | Estado de una sincronización puntual por su `job_id`: en progreso, completado o error, con el resumen de procesos nuevos/actualizados |

**Ejemplo — sincronizar un abogado con rango de fechas** (PowerShell):

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/sabana/sync" `
  -Method Post `
  -Headers @{"X-Desidia-Client" = "control-desidia"} `
  -ContentType "application/json" `
  -Body '{"cedula_abogado": "1234567890", "fecha_desde": "2026-01-01", "fecha_hasta": "2026-03-31"}'
```

Respuesta:

```json
{
  "job_id": "a1b2c3d4e5f6",
  "cedula_abogado": "1234567890",
  "procesos_recibidos": 42,
  "procesos_nuevos": 5,
  "procesos_actualizados": 37,
  "warnings": []
}
```

Si algún proceso de Helena no trae fecha de asignación disponible, se
excluye del rango solicitado (nunca se incluye a ciegas) y queda explícito
en `warnings`.

**Errores** — toda respuesta de error sigue el mismo formato:

```json
{ "error": { "codigo": "CODIGO_STRING", "detalle": "mensaje humano" } }
```

| Código | HTTP | Cuándo ocurre |
|---|---|---|
| `CLIENTE_NO_AUTORIZADO` | 403 | Falta el header `X-Desidia-Client` o no coincide con el configurado |
| `SESION_NO_INICIADA` | 401 | Se llamó un endpoint que necesita sesión sin haber hecho login antes |
| `HELENA_AUTH_ERROR` | 502 | Usuario/contraseña inválidos contra Helena (en login o sync) |
| `CEDULA_INVALIDA` | 422 | La cédula no cumple el formato esperado |
| `RANGO_FECHAS_INVERTIDO` | 422 | `fecha_desde` es posterior a `fecha_hasta` |
| `SYNC_YA_EN_CURSO` | 409 | Ya hay una sincronización corriendo para esa misma cédula |
| `SYNC_JOB_NO_ENCONTRADO` | 404 | El `job_id` consultado no existe |
| `PROCESO_NO_ENCONTRADO` | 404 | El número de proceso no está en la base local |
| `HELENA_UNAVAILABLE` | 502 | Helena respondió un error de servidor o de red |
| `HELENA_TIMEOUT` | 504 | Helena no respondió a tiempo |

Documentación interactiva (Swagger UI) disponible en `/docs` una vez la API
está corriendo — nota: el header `X-Desidia-Client` no aparece ahí como
campo porque lo valida un middleware, no un parámetro declarado del
endpoint; para probar con Swagger hay que confiar en que el middleware lo
exige igual, o usar `Invoke-RestMethod`/`curl` directo.

## Requisitos técnicos

| Componente | Versión | Notas |
|---|---|---|
| Python | 3.13.x | `pyproject.toml` fija `>=3.13,<3.15` |
| Sistema operativo | Windows 10/11 | Control Desidia es una app Windows; la API en sí es portable |
| Espacio en disco | ~250 MB | Entorno virtual + dependencias + BD de desarrollo |
| Git | cualquier versión reciente | Para clonar y contribuir |

## Instalación y ejecución

La guía completa — clonar, instalar, configurar, migrar la base de datos,
correr la API, verificarla y probar contra Helena real — vive en
**[`docs/runbook.md`](docs/runbook.md)**, con cada paso ya verificado de
punta a punta (incluida una corrida completa desde una base de datos
nueva y vacía). Ahí mismo están los comandos de operación en producción,
troubleshooting del header `X-Desidia-Client`, y backup de la base de
datos.

Para desarrollo activo (tests, lint, tipado), ver
[Cómo contribuir](#cómo-contribuir).

## Estructura del proyecto

```
api-desidia-helena/
├── app/
│   ├── main.py                  # Entry point FastAPI (solo wiring)
│   ├── config.py                # Settings (Pydantic Settings, lee .env)
│   ├── domain/                  # Entidades, reglas de negocio, puertos
│   ├── application/             # Casos de uso (un archivo por operación)
│   ├── infrastructure/
│   │   ├── helena/              # Cliente HTTP hacia los servicios de Helena
│   │   ├── persistence/         # Modelos SQLAlchemy + migraciones Alembic
│   │   └── auth/                # Caché de sesión en memoria
│   ├── interfaces/http/         # Routers y schemas de FastAPI
│   └── shared/                  # Logging estructurado, redacción de PII
├── tests/
│   ├── unit/                    # Dominio + aplicación, sin IO
│   ├── integration/             # Repositorios contra SQLite en memoria
│   └── e2e/                     # Endpoints HTTP completos (TestClient)
├── scripts/
│   ├── setup_credentials.py     # Credenciales de Helena para tests locales
│   ├── migrate_legacy_data.py   # Traspaso de datos históricos de Desidia
│   └── enriquecer_abogados.py   # Completa datos del catálogo de abogados
├── integrations/desidia_client/ # Copia de referencia del lado Desidia (ver más abajo)
├── docs/
│   ├── architecture.md          # Vistas C4 + patrones aplicados
│   ├── glossary.md              # Glosario jurídico y técnico
│   └── runbook.md               # Operación día a día
├── .github/workflows/ci.yml     # Lint + tipado + tests en cada push/PR
├── pyproject.toml               # Dependencias y configuración de herramientas
├── alembic.ini                  # Configuración de migraciones
└── .env.example                 # Plantilla de configuración
```

## Integración con Control Desidia

Control Desidia (la aplicación PySide6 que usan los abogados) es un
proyecto aparte, con su propio ciclo de vida — no vive en este
repositorio. Los dos archivos de Desidia que se modificaron para consumir
esta API están respaldados como referencia en
[`integrations/desidia_client/`](integrations/desidia_client/README.md),
con una explicación detallada de qué cambió en cada uno y por qué.

## Decisiones de diseño

| # | Decisión | Motivo |
|---|---|---|
| D-01 | Arquitectura Clean + Anti-Corruption Layer sobre Helena | Aísla a Desidia de cualquier cambio futuro en Helena |
| D-02 | SQLite (WAL) con Alembic, preparado para migrar a Postgres cambiando una sola variable | Cero infraestructura adicional, alcance de 5 usuarios concurrentes |
| D-03 | Auth saliente (hacia Helena): Basic Auth por request | Estándar simple, documentado como deuda técnica para una futura migración a OAuth2 |
| D-04 | Auth entrante (desde Desidia): solo `127.0.0.1` + header `X-Desidia-Client` | Bind local elimina la superficie de ataque externa |
| D-05 | Las credenciales de usuario final nunca se persisten — solo caché en memoria de proceso | Las credenciales son de red (UME), no técnicas — no se deben guardar en disco |
| D-06 | La base de datos reestructurada vive en el mismo archivo que usa Desidia, nunca en un archivo separado | Evita mantener dos fuentes de verdad de la misma información |
| D-07 | Sincronización basada en fecha de asignación del abogado, no en fecha de creación del proceso | Un proceso puede cambiar de abogado responsable en el tiempo |
| D-08 | Solo se sincronizan procesos activos ("en gestión") en esta versión | Los finalizados no requieren seguimiento activo |
| D-09 | La cédula del abogado es la llave estable — el nombre no lo es | Nombres se escriben de formas distintas en distintos sistemas |

## Alcance de este MVP

- Consumo de los dos servicios REST de Helena (procesos + documentos) por
  cédula de abogado.
- Transformación de la estructura de Helena a la estructura de Desidia.
- Persistencia en el esquema reestructurado, en el mismo archivo SQLite de
  Desidia.
- Autenticación por Basic Auth hacia Helena; sesión de usuario final en
  memoria hacia Desidia.
- Sincronización incremental por fecha de asignación.
- Auditoría de accesos (Ley 1581).

## Fuera de alcance (a propósito)

- **Actuaciones judiciales** — vienen de la Rama Judicial, no de Helena.
  Desidia sigue con su flujo actual para esto.
- **Sentencias por correo** — automatización separada, no relacionada con
  Helena.
- **Escritura Desidia → Helena** — solo lectura en esta versión.
- **Migración a PostgreSQL** — el diseño lo permite, pero no se ejecuta
  todavía.

## Calidad y CI

Cada `push` a `main`/`feature` y cada Pull Request hacia `main` corre
automáticamente, vía GitHub Actions:

1. `ruff check` — lint.
2. `black --check` — formato.
3. `mypy --strict` — tipado.
4. `pytest` (sin los tests que requieren red hacia Helena) con reporte de
   cobertura.

Localmente, `pre-commit` corre `ruff` y `ruff-format` (además de
verificaciones básicas de higiene) en cada commit si lo instalas:

```powershell
pre-commit install
```

## Documentación adicional

- [`docs/architecture.md`](docs/architecture.md) — vistas C4 (contexto,
  contenedor, componente) y los patrones de diseño aplicados en detalle.
- [`docs/glossary.md`](docs/glossary.md) — glosario de términos jurídicos
  colombianos y técnicos usados en el código.
- [`docs/runbook.md`](docs/runbook.md) — instalación paso a paso, cómo
  arrancar/detener la API en producción, troubleshooting.
- [`integrations/desidia_client/README.md`](integrations/desidia_client/README.md) —
  qué se modificó del lado de Control Desidia.

## Cómo contribuir

Ver [`CONTRIBUTING.md`](CONTRIBUTING.md) — flujo de ramas, Conventional
Commits, checklist de PR y reglas de arquitectura no negociables.

## Equipo

- **Joan Sebastián Cárdenas Gutiérrez** — desarrollo principal.
- **Miguel Villegas Agudelo** — mentoría técnica y revisión de código.
- **Erik Neftali Ruiz** — servicios REST del lado de Helena.

## Licencia

Ver [`LICENSE`](LICENSE). Este código pertenece a la Subsecretaría de
Defensa de la Alcaldía de Medellín y se distribuye bajo licencia interna.

---

*Este README describe el estado del proyecto tal como está en la rama
`feature`. Si algo aquí queda desactualizado, corrígelo en el mismo PR que
cambia el código relacionado.*
