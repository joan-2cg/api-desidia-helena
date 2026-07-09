# Arquitectura del sistema

Este documento describe la arquitectura de la **API de Integración Desidia
↔ Helena** en tres niveles (modelo C4: contexto, contenedores, componentes),
los patrones aplicados y las reglas de dependencia entre capas.

## Tabla de contenido

- [1. Vista de contexto (C4 nivel 1)](#1-vista-de-contexto-c4-nivel-1)
  - [Frontera del sistema](#frontera-del-sistema)
- [2. Vista de contenedores (C4 nivel 2)](#2-vista-de-contenedores-c4-nivel-2)
  - [Contenedores](#contenedores)
- [3. Vista de componentes (C4 nivel 3) — la API por dentro](#3-vista-de-componentes-c4-nivel-3--la-api-por-dentro)
  - [Direcciones de dependencia (regla dura)](#direcciones-de-dependencia-regla-dura)
- [4. Patrones aplicados](#4-patrones-aplicados)
  - [4.1 Anti-Corruption Layer (Domain-Driven Design)](#41-anti-corruption-layer-domain-driven-design)
  - [4.2 Ports and Adapters (Hexagonal Architecture)](#42-ports-and-adapters-hexagonal-architecture)
  - [4.3 Use Cases (Clean Architecture)](#43-use-cases-clean-architecture)
  - [4.4 Idempotencia (UPSERT)](#44-idempotencia-upsert)
  - [4.5 Structured logging (structlog)](#45-structured-logging-structlog)
  - [4.6 Failfast + retry con backoff](#46-failfast--retry-con-backoff)
- [5. Modelo de datos](#5-modelo-de-datos)
  - [5.1 Diagrama entidad-relación](#51-diagrama-entidad-relación)
  - [5.2 Unificaciones respecto al esquema legado](#52-unificaciones-respecto-al-esquema-legado)
  - [5.3 Campos nuevos o modificados — significado funcional](#53-campos-nuevos-o-modificados--significado-funcional)
- [6. Autenticación y seguridad](#6-autenticación-y-seguridad)
  - [Saliente (esta API → Helena)](#saliente-esta-api--helena)
  - [Entrante (Control Desidia → esta API)](#entrante-control-desidia--esta-api)
  - [Manejo de PII](#manejo-de-pii)
  - [Auditoría (Ley 1581)](#auditoría-ley-1581)
- [7. Estrategia de tests](#7-estrategia-de-tests)
- [8. Estrategia de evolución](#8-estrategia-de-evolución)

---

## 1. Vista de contexto (C4 nivel 1)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                     Ecosistema jurídico digital                           │
│                                                                            │
│  Actores humanos                                                           │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────────────┐     │
│  │  Abogados    │    │ Técnico admin    │    │ Ciudadano/parte      │     │
│  └──────┬───────┘    └────────┬─────────┘    └──────────────────────┘     │
│         │                     │                                            │
│         ▼                     ▼                                            │
│  ┌──────────────────────────────────────────┐                              │
│  │           Control Desidia                 │  ◄─ PySide6 + SQLite         │
│  │  (aplicación de escritorio local)         │                              │
│  └───────────────────┬──────────────────────┘                              │
│                      │ HTTP (localhost)                                    │
│                      ▼                                                     │
│  ┌──────────────────────────────────────────┐                              │
│  │           API Integración (este proyecto)│  ◄─ FastAPI + SQLite (WAL)    │
│  └───────────────────┬──────────────────────┘                              │
│                      │ HTTPS + Basic Auth                                  │
└──────────────────────┼─────────────────────────────────────────────────────┘
                       │
                       ▼
              ┌──────────────────────────────┐
              │   Servicios REST de Helena   │  ◄─ Construidos por el equipo de Helena
              │   (portal SAP NetWeaver)     │     www.medellin.gov.co/...
              └──────────────────────────────┘
                       │
                       ▼
   ┌───────────────────────────────────────────────────┐
   │  Sistemas relacionados (FUERA de esta API):        │
   │  · Rama Judicial / SAMAI (actuaciones)             │
   │  · Outlook (sentencias por correo)                 │
   └───────────────────────────────────────────────────┘
```

### Frontera del sistema

**Dentro** del sistema: esta API y la parte reestructurada de la base de
datos SQLite. Los servicios REST de Helena son un **actor externo** que se
consume, no se construye aquí.

**Fuera:** Control Desidia (lo consume, pero es un proyecto aparte), y los
flujos de Rama Judicial/SAMAI y Outlook (Desidia los mantiene por su cuenta,
sin relación con esta API).

---

## 2. Vista de contenedores (C4 nivel 2)

```
                     ┌──────────────────────────────────┐
                     │  Uvicorn (proceso Python 3.13)   │
                     │                                   │
                     │  ┌──────────────────────────┐    │
                     │  │  FastAPI app             │    │
   HTTP :8000        │  │                          │    │
   localhost   ─────►│  │  Routers                 │    │
                     │  │    /health               │    │
                     │  │    /api/v1/auth/*        │    │
                     │  │    /api/v1/expediente/*  │    │
                     │  │    /api/v1/sabana/*      │    │
                     │  │    /api/v1/sync/status/* │    │
                     │  └──────────────────────────┘    │
                     │            │                      │
                     │            ▼                      │
                     │  ┌──────────────────────────┐    │
                     │  │  Use cases (Application) │    │
                     │  └──────────────────────────┘    │
                     │            │                      │
                     │            ▼                      │
                     │  ┌──────────────────────────┐    │
                     │  │  Ports (Domain)          │    │
                     │  └────┬───────────────┬─────┘    │
                     │       │               │           │
                     │       ▼               ▼           │
                     │  ┌────────┐    ┌──────────────┐  │
                     │  │ Helena │    │ SQLAlchemy   │  │
                     │  │Gateway │    │ Repository   │  │
                     │  └───┬────┘    └──────┬───────┘  │
                     └──────┼────────────────┼──────────┘
                            │                │
                     HTTPS ▼                 ▼ file
                     ┌──────────┐    ┌───────────────────┐
                     │ Helena   │    │ gestion_juridica  │
                     │ (real)   │    │ .db (WAL)         │
                     └──────────┘    └───────────────────┘
```

### Contenedores

1. **Uvicorn + FastAPI** — proceso Python que escucha en `127.0.0.1:8000`.
   Un proceso por equipo (D-06: despliegue local, no centralizado).
2. **SQLite embebida** — el mismo archivo `gestion_juridica.db` que usa
   Control Desidia. WAL activo para permitir lectura concurrente mientras
   se escribe.
3. **Helena** (externo) — los dos servicios REST reales que consume esta
   API, por cédula de abogado.

---

## 3. Vista de componentes (C4 nivel 3) — la API por dentro

```
                    ┌─────────────────────────────────────────────┐
                    │             Interfaces (HTTP)                │
                    │                                              │
                    │   Routers  ─►  Dependencies  ─►  Errors      │
                    │             (inyecta use case + gateway)     │
                    └───────────────────┬──────────────────────────┘
                                        │
                                        ▼
                    ┌─────────────────────────────────────────────┐
                    │             Application                      │
                    │                                              │
                    │   GetExpediente   SyncSabana                 │
                    │   ListarProcesos  LoginHelena  GetSyncStatus │
                    └───────────────────┬──────────────────────────┘
                                        │  usa protocols de
                                        ▼
                    ┌─────────────────────────────────────────────┐
                    │               Domain                         │
                    │                                              │
                    │   Entities:  Proceso, Abogado, Asignacion,   │
                    │              Documento, SyncJob              │
                    │                                              │
                    │   Ports:  HelenaGatewayPort                  │
                    │           ProcesoRepositoryPort               │
                    │           SyncJobRepositoryPort               │
                    │                                              │
                    │   Rules:  encontrar_asignacion_activa(...)   │
                    │           es_asignacion_reciente(...)        │
                    │                                              │
                    │   Exceptions:  ProcesoNoEncontrado,          │
                    │                HelenaUnavailable,            │
                    │                SesionNoIniciada, ...         │
                    └───────────────────▲──────────────────────────┘
                                        │  implementa
                    ┌───────────────────┴──────────────────────────┐
                    │             Infrastructure                   │
                    │                                              │
                    │   HelenaHttpGateway (única implementación    │
                    │   de HelenaGatewayPort — ver ADR-0007)       │
                    │                                              │
                    │   SqliteProcesoRepository                    │
                    │   SqliteSyncJobRepository                    │
                    │                                              │
                    │   SessionCache (credenciales UME en memoria) │
                    │   Alembic migrations (schema físico)         │
                    └──────────────────────────────────────────────┘
```

### Direcciones de dependencia (regla dura)

- **Domain no depende de nadie.** No importa nada fuera del paquete `app.domain`.
- **Application depende solo de Domain** (usa sus Ports para hablar con el mundo).
- **Infrastructure depende de Domain** (implementa sus Ports).
- **Interfaces depende de Domain, Application e Infrastructure** (hace el wiring).

`ruff` marca cualquier import que viole esta dirección.

---

## 4. Patrones aplicados

### 4.1 Anti-Corruption Layer (Domain-Driven Design)

Helena tiene su propio vocabulario: campos en camelCase, IDs y nombres
legibles emparejados (`idJuzgado`/`juzgado`), nombres de campo distintos
entre sus dos servicios para el mismo concepto (`id` en uno, `idproceso` en
el otro). Control Desidia tiene otro vocabulario, en `snake_case` y con
nombres propios.

El ACL vive en `app/infrastructure/helena/schemas.py`: recibe el JSON crudo
de Helena y devuelve entidades del dominio ya traducidas. Si Helena cambia
su formato de respuesta, solo se toca ese archivo — el resto de la
aplicación no se entera.

### 4.2 Ports and Adapters (Hexagonal Architecture)

Cada dependencia externa se abstrae con un `Protocol` en `app/domain/ports/`:

- `HelenaGatewayPort` — contrato de acceso a Helena.
- `ProcesoRepositoryPort` — contrato de persistencia de procesos.
- `SyncJobRepositoryPort` — contrato de trazabilidad de sincronizaciones.

El adapter concreto de Helena (`HelenaHttpGateway`) es la única
implementación de `HelenaGatewayPort` — no existe una versión de prueba con
datos simulados; los tests que ejercitan este flujo corren contra el
ambiente real de pruebas de Helena, marcados `@pytest.mark.real`, y se
saltan limpio si no hay credenciales configuradas localmente.

### 4.3 Use Cases (Clean Architecture)

Un use case = una operación de negocio con entradas y salidas bien
definidas. Cada uno vive en su propio archivo bajo
`app/application/use_cases/`: `GetExpediente`, `SyncSabana`,
`ListarProcesos`, `LoginHelena`, `GetSyncStatus`.

El router no tiene lógica de negocio: solo valida el formato de entrada,
invoca el use case, y mapea la salida a un schema Pydantic de respuesta.

### 4.4 Idempotencia (UPSERT)

Toda operación de sincronización es idempotente:
`INSERT ... ON CONFLICT (...) DO UPDATE` de SQLite. Correr el mismo sync
dos veces produce el mismo estado final — verificado con tests dedicados.

### 4.5 Structured logging (structlog)

Los logs son eventos estructurados (clave/valor), no strings libres. Un
processor de redacción enmascara cédulas y correos antes de escribir a
archivo, para cumplir con la Ley 1581 de protección de datos.

### 4.6 Failfast + retry con backoff

Errores 5xx o de red hacia Helena se reintentan con `tenacity` (backoff
exponencial). Errores 401/403 (falla de autenticación) **no** se
reintentan — se propagan de inmediato como excepción tipada, para forzar
una reautenticación en vez de insistir con credenciales inválidas.

---

## 5. Modelo de datos

El esquema nuevo vive en `app/infrastructure/persistence/models.py` y se
agrega al mismo archivo SQLite que ya usa Control Desidia, sin modificar
ninguna de sus tablas existentes.

| Tabla | Contenido | Relaciones |
|---|---|---|
| `abogados_helena` | Catálogo de abogados, `cedula` como PK | Referenciada por `procesos` y `asignaciones` |
| `procesos` | ~39 campos del contrato real de Helena, fusiona lo que antes eran dos tablas separadas | FK opcional a `abogados_helena` |
| `asignaciones` | Histórico de qué abogado tuvo cada proceso y cuándo | FK a `procesos` y a `abogados_helena` |
| `documentos` | Documentos asociados a un proceso, con enlace directo de descarga | FK a `procesos`, único por `(proceso, enlace)` |
| `sync_jobs` | Un registro por cada sincronización ejecutada — para trazabilidad y evitar sincronizaciones duplicadas simultáneas | Sin FK, tabla operativa |
| `audit_log` | Un registro por cada request a `/api/v1/*` — endpoint, cliente, resultado, latencia | Sin FK, tabla operativa |

Cambios de diseño respecto al esquema anterior de Desidia:

| Antes | Ahora | Motivo |
|---|---|---|
| Cédula del abogado dispersa en varias tablas, sin llave estable clara | `abogados_helena.cedula` como PK explícita | El nombre de una persona no es una llave confiable — puede escribirse de formas distintas |
| Una tabla que mezclaba el concepto de "proceso asignado" con "apoderado" | `asignaciones` — histórico explícito `(proceso, abogado, fecha, estado)` | Un proceso puede cambiar de abogado responsable en el tiempo, y eso necesitaba quedar modelado |
| Fechas guardadas como texto libre | `DateTime(timezone=True)` | Permite comparar y ordenar fechas correctamente, sin parsear texto |
| Cuantía como texto | `Numeric(18, 2)` | Permite aritmética correcta sobre montos |
| Nombres de tabla que colisionaban entre sí (ver más abajo) | Nombres explícitamente distintos cuando hace falta | Ver nota siguiente |

> **Nota — colisión de nombres de tabla.** SQLite compara nombres de tabla
> sin distinguir mayúsculas de minúsculas. La tabla nueva de abogados no se
> pudo llamar `abogados` porque colisionaba con la tabla `Abogados` que
> Control Desidia ya tenía en el mismo archivo — para SQLite, ambos nombres
> son el mismo. Se optó por renombrar la tabla nueva a `abogados_helena` en
> vez de tocar la legada, para no arriesgar romper nada que Desidia ya
> dependiera de esa tabla.

Migración de datos históricos: `scripts/migrate_legacy_data.py` (por lotes,
transaccional por lote, idempotente — correrlo dos veces no duplica nada).

### 5.1 Diagrama entidad-relación

Reemplaza el diagrama que antes solo existía como link de un artifact
(accesible únicamente para quien lo generó, no para el resto del equipo).
Este vive versionado en el repositorio — GitHub renderiza Mermaid nativo en
cualquier `.md`.

```mermaid
erDiagram
    ABOGADOS_HELENA {
        string cedula PK
        string nombres
        string tarjeta_profesional
        string correo
        string genero
        bool activo
        datetime fetched_at
    }
    PROCESOS {
        string numero_proceso PK "= radicado23, puede cambiar (RN-05)"
        bigint id_helena UK "llave estable real de Helena"
        string tipo_proceso
        string despacho
        string estado "vocabulario crudo de Helena si id_helena no es null"
        string cedula_abogado_activo FK
        string nombre_abogado
        datetime fecha_radicacion
        datetime fecha_demanda
        numeric cuantia
        string juzgado
        string rol
        string jurisdiccion
        string cedula_parte
        string nombre_parte
        int anio_decision
        datetime fetched_at
    }
    ASIGNACIONES {
        int id PK
        string numero_proceso FK
        string cedula_abogado FK
        datetime fecha_asignacion "cursor de sync incremental, RN-07"
        datetime fecha_fin
        string estado "Activo / Inactivo"
    }
    DOCUMENTOS {
        int id PK
        string numero_proceso FK
        string tipo_documental
        string file_name
        string file_path "URL directa de descarga"
    }
    SYNC_JOBS {
        string job_id PK
        string cedula_abogado
        string estado "en_progreso / completado / error"
        datetime iniciado_at
        datetime finalizado_at
        string resumen_json
    }
    AUDIT_LOG {
        int id PK
        datetime timestamp
        string endpoint
        string usuario_local
        string cedula_consultada
        string resultado
        int latencia_ms
    }

    ABOGADOS_HELENA ||--o{ PROCESOS : "cedula_abogado_activo"
    ABOGADOS_HELENA ||--o{ ASIGNACIONES : "cedula_abogado"
    PROCESOS ||--o{ ASIGNACIONES : "numero_proceso"
    PROCESOS ||--o{ DOCUMENTOS : "numero_proceso"
```

`SYNC_JOBS` y `AUDIT_LOG` no tienen relaciones declaradas (tablas
operativas, sin FK) — quedan en el diagrama para completitud, sin flechas.

Lista exhaustiva de columnas (más de las que caben legible en el diagrama de
arriba, especialmente en `procesos` — ~39 campos del contrato real de
Helena): fuente de verdad en
[`app/infrastructure/persistence/models.py`](../app/infrastructure/persistence/models.py).

### 5.2 Unificaciones respecto al esquema legado

| Se unificaron | En | Qué reemplazan y por qué |
|---|---|---|
| `Helena` + `Data_Proceso` (tablas legadas separadas) | `procesos` | Ambas describían el mismo concepto — un proceso judicial — con columnas parcialmente redundantes entre sí. Fusionarlas en una sola tabla elimina la necesidad de hacer `JOIN` para leer un proceso completo, y deja un solo lugar donde agregar los ~25 campos nuevos del contrato real de Helena. |
| `Apoderados` (tabla legada, mal concebida — mezclaba "quién es el apoderado" con "qué proceso tiene asignado ahora") | `asignaciones` | Se separó el concepto: `asignaciones` es ahora un histórico explícito `(proceso, abogado, fecha_asignacion, fecha_fin, estado)`, capaz de responder "¿quién tuvo este proceso en tal fecha?" — algo que la tabla vieja no podía modelar porque solo guardaba el estado actual. |
| `Abogados` (tabla legada, PK autoincremental sin llave de negocio) | `abogados_helena` | La cédula pasa a ser la clave primaria explícita (RN-06) en vez de un ID interno sin significado — necesario porque Helena identifica abogados por cédula, no por un ID propio de Desidia. Nombre con sufijo `_helena` por la colisión de nombres de tabla insensible a mayúsculas de SQLite (ver ADR-0008). |
| `Expediente_Helena` (tabla legada) | `documentos` | Mismo concepto, ahora con restricción `UNIQUE(numero_proceso, file_path)` para que sincronizar dos veces no duplique el mismo documento. |

### 5.3 Campos nuevos o modificados — significado funcional

Los campos listados abajo son los que **no existían** en el esquema legado y
llegaron con el contrato real de Helena (confirmado 6-8 jul 2026, ver
`app/infrastructure/helena/CLAUDE.md`), o cuyo **tipo cambió**:

| Campo | Tabla | Tipo | Restricción | Significado funcional |
|---|---|---|---|---|
| `id_helena` | `procesos` | `BigInteger` | `UNIQUE`, nullable | Identificador estable que asigna Helena — a diferencia de `numero_proceso` (el radicado), este **nunca cambia**. Es la llave real que usa el UPSERT para detectar que dos filas son "el mismo proceso" aunque el radicado haya cambiado (RN-05). `NULL` si el proceso solo viene de la migración legacy y nunca pasó por un sync real. |
| `radicado23` | `procesos` | `String(23)` | — | El radicado judicial de 23 dígitos, tal como lo expone Helena. Casi siempre igual a `numero_proceso`, salvo en el breve intervalo entre un cambio de radicado en Helena y la siguiente sincronización. |
| `fecha_asignacion` | `asignaciones` | `DateTime(timezone=True)` | `NOT NULL` | La fecha que Helena reporta como "cuándo se le asignó este proceso a este abogado" — es el cursor que usa RF-04/RN-07 para filtrar por rango. No existía ningún campo equivalente en el esquema legado; se resolvió el 8 jul cuando Erik lo agregó al contrato real (P-09). |
| `anio_decision` | `procesos` | `Integer` | nullable | Año estimado de resolución del proceso, según Helena. Campo nuevo confirmado relevante por Erik el 8 jul (P-10) — no tiene equivalente legado. |
| `estado` | `procesos` | `String(50)` | — | **Cambió de significado**, no solo de tipo: si `id_helena` no es `NULL`, trae el vocabulario crudo real de Helena (`"gestión"`, minúsculas, y otros valores aún no catalogados formalmente). Si `id_helena` es `NULL` (proceso solo migrado del legado), el script de migración lo normalizó a `"Activo"` — una etiqueta propia que **no** es parte del vocabulario de Helena. Un consumidor que filtre por texto debe tratar ambos casos distinto (hallazgo 7 jul, ver `docs/diario.md`). |
| `cuantia` | `procesos` | `Numeric(18, 2)` | — | Antes era texto libre en el esquema legado (sin garantía de formato numérico); ahora permite sumas, comparaciones y ordenamiento correctos. |
| `fecha_radicacion`, `fecha_demanda`, `fetched_at`, `fecha_registro` | `procesos` | `DateTime(timezone=True)` | — | Antes texto libre sin zona horaria; ahora tipadas y comparables. `fetched_at` es nueva — marca cuándo se trajo esa fila de Helena por última vez, útil para detectar snapshots obsoletos (ver ejemplo real en el runbook, sección de prueba de fuego). |
| `cedula_parte`, `nombre_parte`, `cedula_abogado_parte`, `nombre_abogado_parte` | `procesos` | `String` | — | Datos de la contraparte del proceso — no existían en el esquema legado, vienen directo del contrato real de Helena. |

---

## 6. Autenticación y seguridad

### Saliente (esta API → Helena)

Basic Auth por request:

```
Authorization: Basic <base64(usuario:contraseña)>
```

Las credenciales son las de red (UME) del usuario final de Control Desidia,
capturadas una sola vez al iniciar sesión (`POST /api/v1/auth/login`) y
mantenidas **solo en memoria** del proceso mientras sigue corriendo — nunca
se escriben en disco. Es una decisión deliberada: si el proceso se cierra,
la sesión desaparece con él.

Basic Auth sobre HTTPS es una decisión aceptada por el plazo del proyecto;
está documentada como deuda técnica para una futura migración a OAuth 2.0.

### Entrante (Control Desidia → esta API)

Bind exclusivo a `127.0.0.1` — ningún acceso posible desde fuera del
equipo. Además, el header `X-Desidia-Client` es obligatorio en todo
`/api/v1/*` para trazabilidad y para poder rechazar clientes no
reconocidos en el futuro.

### Manejo de PII

`structlog` con un processor de redacción: cédulas y correos se enmascaran
antes de escribir a archivo. Los cuerpos completos de las respuestas HTTP
nunca se registran en el log.

### Auditoría (Ley 1581)

La tabla `audit_log` registra cada request a `/api/v1/*`: timestamp,
endpoint, cliente, cédula o número de proceso consultado, resultado y
latencia.

---

## 7. Estrategia de tests

Pirámide de tests, de más rápidos/numerosos a más lentos/costosos:

```
      ┌──────────┐
      │   e2e    │  Endpoints HTTP completos (TestClient). Algunos,
      │          │  marcados `real`, ejercitan Helena de verdad.
      ├──────────┤
      │integration│ Repositorios contra SQLite en memoria.
      ├──────────┤
      │   unit   │  Dominio + aplicación, con dobles de prueba locales.
      │          │  Sin IO, sin red.
      └──────────┘
```

61 tests en total, ~90% de cobertura sobre `app/`. Los tests de dominio
usan `hypothesis` (property-based testing) para verificar invariantes de
negocio con muchos casos generados automáticamente, no solo ejemplos
puntuales.

---

## 8. Estrategia de evolución

- **Versionamiento de API**: todo bajo `/api/v1/`. Si el contrato de Helena
  cambia de forma incompatible, se sube a `/api/v2/` sin romper lo que ya
  consume Control Desidia.
- **Migración a PostgreSQL** (deuda documentada): el diseño lo permite
  cambiando una sola variable de configuración (`DATABASE_URL`), sin tocar
  modelos ni repositorios.
- **OAuth 2.0** (deuda documentada): reemplazaría Basic Auth en
  `HelenaHttpGateway` sin que los use cases se enteren del cambio.
- **Streaming de progreso (SSE)** para la carga inicial masiva de un
  abogado nuevo — la sincronización en sí ya funciona; falta solo la
  barra de progreso visual en tiempo real.
