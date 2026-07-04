# Arquitectura del sistema

> Última actualización: 3 jul 2026 · Versión 1.0

Este documento describe la arquitectura de la **API de Integración Desidia ↔ Helena** en tres niveles (modelo C4: Contexto, Contenedores, Componentes), los patrones aplicados y las reglas de dependencia entre capas.

Para el análisis funcional completo (RF/RNF, reglas de negocio, actores) ver `docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx`.

---

## 1. Vista de contexto (C4 nivel 1)

```
┌──────────────────────────────────────────────────────────────────────────┐
│                     Ecosistema jurídico digital                           │
│                                                                            │
│  Actores humanos                                                           │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────────────┐     │
│  │  Abogado (4) │    │ Técnico admin (1)│    │ Ciudadano/parte      │     │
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
              │   Servicios REST de Helena   │  ◄─ Los construye Erik
              │   (SAP NetWeaver Portal)     │     www.medellin.gov.co/…
              └──────────────────────────────┘
                       │
                       ▼
   ┌───────────────────────────────────────────────────┐
   │  Sistemas relacionados (FUERA de esta API):        │
   │  · SAMAI (Consejo de Estado)                       │
   │  · Rama Judicial (actuaciones)                     │
   │  · Outlook (sentencias por correo)                 │
   └───────────────────────────────────────────────────┘
```

### Frontera del sistema

**Dentro** del sistema: la API Integración, la BD SQLite reestructurada. Los servicios REST de Helena son **actor externo** que consumimos, no los construimos.

**Fuera**: Desidia (la consume pero no le pertenece), SAMAI y Outlook (flujos separados que Desidia mantiene por scraping).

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
                     │  │    /api/v1/expediente/*  │    │
                     │  │    /api/v1/sabana/*      │    │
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
                     │ (Erik)   │    │ .db (WAL)         │
                     └──────────┘    └───────────────────┘
```

### Contenedores

1. **Uvicorn + FastAPI** — proceso Python que escucha en `127.0.0.1:8000`. Un proceso por equipo.
2. **SQLite embebida** — archivo `gestion_juridica.db` en el disco local. **Compartida** con Desidia (misma BD). WAL activo para lectura concurrente.
3. **Helena** (externo) — dos servicios REST del Centro de Competencias.

---

## 3. Vista de componentes (C4 nivel 3) — La API por dentro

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
                    │   GetExpediente   SyncSabana   Bootstrap     │
                    │                                              │
                    └───────────────────┬──────────────────────────┘
                                        │  usa protocols de
                                        ▼
                    ┌─────────────────────────────────────────────┐
                    │               Domain                         │
                    │                                              │
                    │   Entities:  Proceso, Apoderado, Abogado,    │
                    │              Asignacion, Documento           │
                    │                                              │
                    │   Ports:  HelenaGatewayPort                  │
                    │           ProcesoRepositoryPort              │
                    │           AbogadoRepositoryPort              │
                    │                                              │
                    │   Rules:  encontrar_asignacion_activa(...)   │
                    │           es_asignacion_reciente(...)        │
                    │                                              │
                    │   Exceptions:  ProcesoNoEncontrado,          │
                    │                HelenaUnavailable, ...        │
                    └───────────────────▲──────────────────────────┘
                                        │  implementa
                    ┌───────────────────┴──────────────────────────┐
                    │             Infrastructure                   │
                    │                                              │
                    │   FakeHelenaGateway   HelenaHttpGateway      │
                    │                                              │
                    │   SqliteProcesoRepository                    │
                    │   SqliteAbogadoRepository                    │
                    │                                              │
                    │   Alembic migrations (schema físico)         │
                    │   Keyring (credenciales)                     │
                    └──────────────────────────────────────────────┘
```

### Direcciones de dependencia (regla dura)

- **Domain no depende de nadie.** No importa nada de fuera del paquete `app.domain`.
- **Application depende sólo de Domain** (usa sus Ports para hablar con el mundo).
- **Infrastructure depende de Domain** (implementa sus Ports).
- **Interfaces depende de Domain, Application e Infrastructure** (para hacer wiring).

Si un módulo viola esa regla, el linter debería marcarlo. En este proyecto lo hace `ruff` con el conjunto de reglas de imports.

---

## 4. Patrones aplicados

### 4.1 Anti-Corruption Layer (Domain-Driven Design)

Helena tiene su propio idioma: campos posicionales llamados `primero`, `segundo`, `tercero`, envelope JSON `{"DATOS": [...]}`, IDs como listas de un elemento. Desidia tiene otro idioma: nombres semánticos, estructuras planas 1×1.

El ACL vive en `app/infrastructure/helena/schemas.py`: recibe el JSON crudo de Helena y devuelve entidades del dominio. Si Helena cambia de idioma, sólo se toca ese archivo.

**Analogía:** el ACL es un traductor consecutivo en una cumbre. Nunca deja hablar directo a las dos partes, aunque el mensaje sea trivial.

### 4.2 Ports and Adapters (Hexagonal Architecture)

Cada dependencia externa se abstrae con un `Protocol` en `app/domain/ports/`:

- `HelenaGatewayPort` — contrato de acceso a Helena.
- `ProcesoRepositoryPort` — contrato de persistencia de procesos.
- `AbogadoRepositoryPort` — contrato de persistencia de abogados.

Los adapters concretos viven en `app/infrastructure/`:

- `FakeHelenaGateway` — implementación con datos deterministas para desarrollo y tests.
- `HelenaHttpGateway` — implementación real con httpx contra los servicios de Erik.
- `SqliteProcesoRepository` — implementación SQLAlchemy async.

Esto permite: (a) trabajar todo el fin de semana sin depender de Erik, (b) escribir tests unitarios de use cases pasándoles mocks, (c) el día que aparezcan los servicios reales, sólo se cambia el binding en `app/interfaces/http/dependencies.py`.

### 4.3 Use Cases (Clean Architecture)

Un use case = una operación de negocio con inputs y outputs bien definidos. Cada uno vive en un archivo separado bajo `app/application/use_cases/`:

- `get_expediente.py` — `GetExpediente.execute(numero_proceso: str) -> Proceso`.
- `sync_sabana.py` — `SyncSabana.execute(cedula, desde, hasta) -> ResumenSync`.
- `bootstrap_abogado.py` (pendiente) — `Bootstrap.execute(cedula) -> AsyncIterator[Progress]`.

El router no tiene lógica de negocio: sólo valida input, invoca el use case, mapea output a Pydantic. Los tests del use case corren en microsegundos.

### 4.4 Idempotencia (UPSERT)

Todas las operaciones de sincronización son idempotentes. Se implementa con `INSERT ... ON CONFLICT (...) DO UPDATE` de SQLite (equivalente a `INSERT ... ON CONFLICT DO UPDATE` de PostgreSQL). Correr el mismo sync dos veces produce el mismo estado.

### 4.5 Structured Logging (structlog)

Cada request trae un `trace_id` inyectado por middleware. Los logs son key/value serializados. Un processor de redacción enmascara cédulas y correos antes de escribir a archivo (Ley 1581).

### 4.6 Failfast + Retry con backoff

Errores 5xx de Helena se reintentan hasta 3 veces con `tenacity` (backoff exponencial: 1s, 2s, 4s). Errores 4xx (auth, formato) NO se reintentan — se propagan como excepciones tipadas.

---

## 5. Modelo de datos (reestructuración)

El schema nuevo vive en `app/infrastructure/persistence/models.py`. Cambios respecto a la BD vieja:

| Antes (BD Desidia vieja) | Ahora (reestructurada) | Motivo |
|---|---|---|
| `Apoderados` (id, Numero_Proceso, Identificacion, Nombre, Fecha_Asignacion, Estado) — modelada como procesos | `asignaciones` (numero_proceso FK, cedula_abogado FK, fecha_asignacion, fecha_fin, estado) — histórico N:M | Erik detectó el diseño incorrecto en la reunión |
| `Abogados.Id_Abogado` INTEGER como PK | `abogados.cedula` como PK (String) | La cédula es la llave estable (RN-06) |
| `Helena.Abogado` como texto libre | `procesos.cedula_abogado_activo` FK a `abogados` | Elimina la vista `Vista_Abogados_Faltantes` — ya no puede desalinearse |
| `Actuaciones.NumeroProceso` (sin guion) vs `Numero_Proceso` (con guion) en el resto | `numero_proceso` (snake_case consistente) en todas las tablas | Un solo estilo |
| `current_user.Helena_pwrd` / `Samai_pwrd` | Eliminado; credenciales sólo en keyring | Cumplimiento de seguridad |
| `Data_Proceso.Link_Exp_Rama` / `Link_Litigio` (0% completitud) | Eliminados | Columnas muertas verificadas en el diccionario |
| Fechas como `TEXT` | `DateTime(timezone=True)` ISO 8601 UTC | Parsing correcto, orden nativo |
| `Cuantia` como `TEXT` | `Numeric(18, 2)` | Aritmética correcta |
| Cero foreign keys declaradas | FKs declaradas + activas | Integridad referencial |

Migración de datos viejos a nuevos: script `scripts/migrate_legacy_data.py` (chunks de 500, transaccional por chunk, idempotente).

---

## 6. Autenticación y seguridad

### Outbound (nosotros → Helena)

Basic Auth por request en header:

```
Authorization: Basic <base64(usuario:contraseña)>
```

Credenciales gestionadas por `keyring` del sistema operativo (Windows Credential Locker). Namespace `Helena.API.Medellin` (nuevo, distinto al del RPA para separar responsabilidades). Nunca se guardan en `.env` versionado ni en código.

**Es deuda técnica documentada.** Se aceptó Basic Auth por plazo (Erik + Fabián). Deben migrarse a OAuth 2.0 cuando el proyecto se estabilice.

### Inbound (Desidia → nosotros)

Bind exclusivamente en `127.0.0.1`. Ningún firewall externo puede alcanzar. Verificación mínima del header `X-Desidia-Client: control-desidia/<version>` para trazabilidad y para poder deprecar clientes viejos.

### Manejo de PII

`structlog` con processor de redacción: cédulas y correos se enmascaran a `[REDACTED:CEDULA]` y `[REDACTED:EMAIL]` antes de persistir a archivo. Los payloads de las respuestas HTTP no se logean nunca en INFO.

### Auditoría (Ley 1581)

Tabla `audit_log` registra cada consulta con: timestamp, endpoint, número de proceso consultado (si aplica), cédula consultada (redactada opcionalmente), resultado, latencia.

---

## 7. Observabilidad

Métricas mínimas expuestas (roadmap Día 3):

- Contador de requests por endpoint.
- Latencia p50 / p95 por endpoint.
- Tasa de error hacia Helena.
- Tamaño de la BD SQLite.

Endpoint `/api/v1/metrics` (formato Prometheus). Por ahora se leen manualmente; a futuro se pueden enchufar a Grafana si la Alcaldía tiene stack.

---

## 8. Estrategia de tests

Pirámide:

```
         ┌────────┐
         │  E2E   │  ~6 tests · TestClient + FakeHelenaGateway
         └────────┘
       ┌────────────┐
       │Integración │  ~15 tests · repos contra SQLite in-memory
       └────────────┘
     ┌────────────────┐
     │    Unitarios   │  ~40 tests · Domain + Application con mocks
     └────────────────┘
```

Cobertura objetivo: **≥80% en domain/**, **≥70% en application/**, **≥50% global**. Los tests de dominio son property-based con `hypothesis` para asegurar invariantes.

---

## 9. Estrategia de evolución

- **Versionamiento de API**: todos los endpoints bajo `/api/v1/`. Cuando Helena cambie contrato, se sube a `/api/v2/` y Desidia migra sin romper V1.
- **Migración a PostgreSQL** (deuda documentada): cambio de `DATABASE_URL` sin tocar modelos ni repos.
- **OAuth 2.0** (deuda documentada): reemplaza Basic Auth en el `HelenaHttpGateway`. Los use cases no se enteran.
- **Absorción por Helena** (visión a largo plazo): esta API queda como puente temporal por diseño. Cuando Helena implemente las funcionalidades de Desidia nativamente, se deprecia gradualmente.

---

## 10. Referencias

- `docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx` — análisis funcional completo.
- `docs/reference/Diseno_API_Integracion_Helena_Desidia.md` — diseño técnico detallado (contratos, schema, código).
- `docs/adr/` — decisiones arquitectónicas registradas.
- `docs/glossary.md` — términos del dominio y técnicos.
