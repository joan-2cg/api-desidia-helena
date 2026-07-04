# Diseño Técnico y Roadmap — API de Integración Desidia ↔ Helena

> **Autor:** Joan Sebastián Cárdenas (con acompañamiento de Miguel Villegas Agudelo)
> **Fecha:** 2 de julio de 2026 · **Entrega:** miércoles 8 de julio de 2026
> **Alcance:** API intermedia (FastAPI) tipo *Anti-Corruption Layer* entre Helena (SAP) y Desidia (PySide6 + SQLite)
> **Documento vivo.** Se ajusta cuando llegue el contrato oficial de Erik.

---

## 0. Resumen ejecutivo

| Decisión | Elección | Rationale corto |
|---|---|---|
| Stack | FastAPI + Pydantic v2 + SQLAlchemy 2.0 (async) + Uvicorn | Match con Python del RPA existente y con tu experiencia FastAPI |
| BD | SQLite (WAL) con schema nuevo relacional + Alembic | Cero infra en 4 días; SQLAlchemy permite migrar a Postgres sin reescribir |
| Despliegue | Local por equipo, `127.0.0.1:8000`, integrado a `Iniciar_ControlDesidia.bat` | Elimina problema de VLAN/IP dinámica; 5 usuarios; auth trivial |
| Auth outbound (Helena) | Basic Auth (usuario/contraseña por request en header) | Decisión de reunión; documentado como temporal |
| Auth inbound (Desidia) | Ninguna (localhost) + verificación de origen | Superficie de ataque cero al escuchar sólo en 127.0.0.1 |
| Sync | Bootstrap full inicial + incrementales por `Fecha_Asignacion` | Erik + Miguel lo definieron así |
| Arquitectura | Clean Architecture (4 capas) + Dependency Inversion + ACL | Permite mocks del gateway antes de que Erik entregue |

---

## 1. Contratos de nuestra API — la que consume Desidia

Todos los endpoints bajo `/api/v1/`. Todos devuelven `application/json`. Nadie autentica en localhost (escuchamos sólo en 127.0.0.1), pero exigimos header `X-Desidia-Client: control-desidia/<version>` para trazabilidad.

### 1.1 `GET /api/v1/expediente/{numero_proceso}`

Uso: consulta puntual de un proceso desde `Ver_Expediente.py` en Desidia.

**Path params:** `numero_proceso: str` (validado contra regex de radicado colombiano)

**Response 200:**

```json
{
  "numero_proceso": "05001310300120240012300",
  "tipo_proceso": "Demandas",
  "solicitante": "Ana Maria Pérez López",
  "despacho": "Juzgado 01 Civil del Circuito de Medellín",
  "estado": "Activo",
  "fecha_registro": "2024-03-15",
  "helena_tema": "Responsabilidad Contractual",
  "helena_subtema": "Incumplimiento",
  "apoderado_contraparte": "Juan Rodríguez",
  "secretaria_generadora": "Secretaría Jurídica",
  "cuantia": "50000000",
  "apoderados": [
    {
      "identificacion": "1234567890",
      "nombre": "Luis Alfredo Londoño Sánchez",
      "fecha_asignacion": "2024-03-15",
      "estado": "Activo"
    }
  ],
  "documentos": [
    {
      "link": "https://.../doc/xyz.pdf",
      "tipo": "Demanda inicial",
      "fecha_notificacion": "2024-03-15",
      "fecha_creacion": "2024-03-14",
      "nombre_archivo": "demanda_ana_perez.pdf"
    }
  ],
  "_meta": {
    "fetched_at": "2026-07-05T14:22:11Z",
    "source": "helena_live"
  }
}
```

**Errors:**
- `404 PROCESO_NO_ENCONTRADO`: el proceso no existe en Helena.
- `502 HELENA_UNAVAILABLE`: el servicio de Erik no respondió o dio 5xx.
- `504 HELENA_TIMEOUT`: la llamada a Helena excedió 60s.
- `422 NUMERO_PROCESO_INVALIDO`: no cumple el formato de radicado.

### 1.2 `POST /api/v1/sabana/sync`

Uso: sincronización de una cédula de abogado en un rango de fechas. Es **POST** porque el sync escribe en la BD local aunque no reciba body — la operación no es idempotente en el sentido HTTP (aunque el resultado sí es idempotente).

**Body:**

```json
{
  "cedula_abogado": "43567890",
  "fecha_desde": "2026-01-01",
  "fecha_hasta": "2026-07-01",
  "modo": "incremental"
}
```

- `cedula_abogado`: str obligatorio. Ojo: no email, no nombre — cédula, porque es la única llave estable según discutió Erik.
- `fecha_desde/hasta`: opcionales; si ambas ausentes, se hace **sync completo del abogado** (bootstrap).
- `modo`: `"incremental"` (default) | `"replace"` (borra + reinserta el rango). Reemplazo se usa solo si Miguel detecta corrupción.

**Response 200:**

```json
{
  "job_id": "b7c9-fe12",
  "cedula_abogado": "43567890",
  "rango": { "desde": "2026-01-01", "hasta": "2026-07-01" },
  "resumen": {
    "procesos_recibidos": 127,
    "procesos_nuevos": 12,
    "procesos_actualizados": 43,
    "procesos_sin_cambio": 72,
    "apoderados_upsert": 189,
    "expedientes_upsert": 1420,
    "duracion_ms": 14320
  },
  "warnings": [
    { "codigo": "APODERADO_INCONSISTENTE", "numero_proceso": "0500...", "detalle": "cedula_apoderado en Helena no aparece en catálogo local Abogados" }
  ],
  "_meta": { "fetched_at": "2026-07-05T14:22:11Z", "source": "helena_live" }
}
```

**Errors:**
- `422 CEDULA_INVALIDA`, `422 RANGO_FECHAS_INVERTIDO`
- `502 HELENA_UNAVAILABLE`, `504 HELENA_TIMEOUT`, `409 SYNC_YA_EN_CURSO` (para evitar dos syncs concurrentes de la misma cédula)

### 1.3 `POST /api/v1/sabana/bootstrap`

Uso: carga inicial masiva de todos los procesos históricos de una cédula. Se ejecuta **una sola vez por abogado** cuando se onboarda un equipo nuevo. Diferencia con `/sync` sin rango: hace batching por chunks de 500 (idéntico al `Update_Helena_API.py` actual), reporta progreso vía SSE (`text/event-stream`).

**Body:** `{ "cedula_abogado": "43567890" }`

**Response:** stream de eventos `data: {"procesados": 500, "total_estimado": 4500}` hasta el evento final con el resumen tipo 1.2.

### 1.4 `GET /api/v1/sync/status/{job_id}` y `GET /api/v1/health`

Endpoints de plumbing. `health` retorna `{"ok": true, "helena_reachable": true, "db_ok": true, "version": "..."}`. Se llama cada 30s desde Desidia UI para mostrar semáforo verde/rojo.

---

## 2. Contrato esperado de los endpoints de Erik (Helena → nosotros)

Estos son los endpoints que **Erik construye del lado Helena**. Nuestra inferencia — a validar contra su documento oficial.

### 2.1 `GET https://<helena_base>/api/expediente?id_proceso={NP}`

Retorna un solo objeto con estructura idéntica a la de nuestra 1.1 (sin `_meta`, sin campo `documentos.link` normalizado). Nosotros normalizamos.

### 2.2 `GET https://<helena_base>/api/sabana?cedula={C}&desde={F1}&hasta={F2}`

Retorna **lista plana** de objetos:

```json
{
  "count": 127,
  "items": [
    { "numero_proceso": "...", "tipo_proceso": "...", "solicitante": "...",
      "despacho": "...", "estado": "...", "fecha_registro": "...",
      "helena_tema": "...", "helena_subtema": "...", "apoderado_contraparte": "...",
      "secretaria_generadora": "...", "cuantia": "...",
      "cedula_apoderado_activo": "...", "nombre_apoderado_activo": "...",
      "fecha_asignacion": "..." }
  ]
}
```

**Ambos** endpoints se autentican con `Authorization: Basic base64(user:pass)`. **Ambos** viven bajo `https://www.medellin.gov.co/...` por lo definido con Erik.

### 2.3 Adaptador de campos raros

`Update_Helena_API.py` mapea `primero → Numero_Proceso, segundo → Tipo_Proceso, tercero → Solicitante, cuarto → Despacho, quinto → Estado, sexto → Abogado, fecha_demanda → Fecha`. **Si Erik hereda ese vicio, nuestro `helena/schemas.py` lo esconde** en un `HelenaBandejaItemRawSchema` que se convierte a `ProcesoDTO` limpio. Desidia nunca ve `primero/segundo/tercero`.

---

## 3. Nuevo schema de BD

### 3.1 Principios

Nombres consistentes en **snake_case**. Foreign keys **declaradas** y activas (`PRAGMA foreign_keys = ON` + FK en el DDL). Índices sobre todas las columnas de filtro frecuente. `TEXT` para IDs de proceso porque conservan ceros a la izquierda. `TIMESTAMP` (ISO 8601 UTC) reemplazando los `TEXT` con fechas mal parseadas.

### 3.2 Modelos SQLAlchemy

```python
# app/infrastructure/persistence/models.py

from sqlalchemy.orm import Mapped, mapped_column, relationship, DeclarativeBase
from sqlalchemy import ForeignKey, Index, UniqueConstraint, DateTime, Numeric
from datetime import datetime
from typing import Optional

class Base(DeclarativeBase): pass


class Abogado(Base):
    __tablename__ = "abogados"
    cedula:      Mapped[str] = mapped_column(primary_key=True)      # PK real, no id auto
    nombres:     Mapped[str]
    tarjeta_profesional: Mapped[Optional[str]]
    correo:      Mapped[Optional[str]]
    genero:      Mapped[Optional[str]]
    activo:      Mapped[bool] = mapped_column(default=True)
    procesos:    Mapped[list["Proceso"]] = relationship(back_populates="abogado_activo")


class Proceso(Base):
    __tablename__ = "procesos"
    numero_proceso:       Mapped[str] = mapped_column(primary_key=True)
    tipo_proceso:         Mapped[Optional[str]]
    solicitante:          Mapped[Optional[str]]
    despacho:             Mapped[Optional[str]]
    estado:               Mapped[Optional[str]]
    fecha_registro:       Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    helena_tema:          Mapped[Optional[str]]
    helena_subtema:       Mapped[Optional[str]]
    apoderado_contraparte:Mapped[Optional[str]]
    secretaria_generadora:Mapped[Optional[str]]
    cuantia:              Mapped[Optional[Numeric]] = mapped_column(Numeric(18, 2))
    cedula_abogado_activo:Mapped[Optional[str]] = mapped_column(ForeignKey("abogados.cedula"))
    fetched_at:           Mapped[datetime] = mapped_column(DateTime(timezone=True))
    abogado_activo:       Mapped[Optional["Abogado"]] = relationship(back_populates="procesos")
    asignaciones:         Mapped[list["Asignacion"]] = relationship(cascade="all, delete-orphan")
    documentos:           Mapped[list["Documento"]] = relationship(cascade="all, delete-orphan")

Index("ix_procesos_estado",           Proceso.estado)
Index("ix_procesos_cedula_abogado",   Proceso.cedula_abogado_activo)
Index("ix_procesos_fecha_registro",   Proceso.fecha_registro)


class Asignacion(Base):
    """Reemplaza la tabla Apoderados mal concebida.
    Ahora es: (Abogado, Proceso, Fecha, Estado). Histórico de asignaciones."""
    __tablename__ = "asignaciones"
    id:             Mapped[int] = mapped_column(primary_key=True)
    numero_proceso: Mapped[str] = mapped_column(ForeignKey("procesos.numero_proceso"))
    cedula_abogado: Mapped[str] = mapped_column(ForeignKey("abogados.cedula"))
    fecha_asignacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_fin:      Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estado:         Mapped[str]  # "Activo" | "Sustituido" | "Retirado"
    __table_args__ = (
        UniqueConstraint("numero_proceso", "cedula_abogado", "fecha_asignacion",
                         name="uq_asignacion_unica"),
        Index("ix_asignaciones_cedula_fecha", "cedula_abogado", "fecha_asignacion"),
    )


class Documento(Base):
    __tablename__ = "documentos"
    id:             Mapped[int] = mapped_column(primary_key=True)
    numero_proceso: Mapped[str] = mapped_column(ForeignKey("procesos.numero_proceso"))
    link:           Mapped[str]
    tipo:           Mapped[Optional[str]]
    fecha_notificacion: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    fecha_creacion: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    nombre_archivo: Mapped[Optional[str]]
    __table_args__ = (
        UniqueConstraint("numero_proceso", "link", name="uq_documento_unico"),
        Index("ix_documentos_proceso", "numero_proceso"),
    )


class SyncJob(Base):
    """Trazabilidad de sync corridos. Requerido para 409 SYNC_YA_EN_CURSO
    y para auditoría."""
    __tablename__ = "sync_jobs"
    job_id:         Mapped[str] = mapped_column(primary_key=True)  # uuid corto
    cedula_abogado: Mapped[str]
    fecha_desde:    Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    fecha_hasta:    Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estado:         Mapped[str]  # "en_curso" | "ok" | "fallido"
    iniciado_at:    Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finalizado_at:  Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resumen_json:   Mapped[Optional[str]]  # blob JSON con resumen y warnings
```

### 3.3 Cambios clave respecto al schema viejo

| Antes | Ahora | Motivo |
|---|---|---|
| `Apoderados` con estructura de `(proceso, identificacion, nombre, fecha, estado)` | `Asignacion` con `(proceso_fk, abogado_fk, fecha, estado)` + histórico | Erik detectó que estaba mal concebida |
| `Abogados.Id_Abogado` numérico como PK | `Abogado.cedula` como PK | La cédula es la llave estable, no un autoincrement |
| `Helena.Abogado` como texto libre | `Proceso.cedula_abogado_activo` FK a `abogados` | Elimina la vista `Vista_Abogados_Faltantes` — ya no puede desalinearse |
| `NumeroProceso` (Actuaciones) vs `Numero_Proceso` (resto) | `numero_proceso` en todas | Un solo estilo |
| `current_user.Helena_pwrd/Samai_pwrd` | Eliminado. Credenciales sólo en `keyring` | Cumplimiento seguridad |
| `Data_Proceso.Link_Exp_Rama/Link_Litigio` (0%) | Eliminados | Columnas muertas |
| `Actuaciones.Fecha_inicia_Termino/Fecha_finaliza_Termino` (0%) | Eliminados | Columnas muertas |
| `Sentencias.Tramite/Estado` (0%) | Eliminados | Columnas muertas |
| Todas las fechas como `TEXT` | `DateTime(timezone=True)` ISO 8601 UTC | Parsing correcto, ordering nativo |

### 3.4 Tablas que NO cambian en esta fase

`Actuaciones`, `Instancias`, `Sentencias`, `G_Novedades`, `G_Actuaciones`, `Folder`, `TablaDiaHabil`, `TablaFestivos`. Se conservan tal cual porque no vienen de Helena y no son parte del alcance. En Alembic los declaramos sólo con reflexión y les agregamos las FKs faltantes a `procesos.numero_proceso`.

### 3.5 Estrategia de migración

Alembic con dos migraciones: `001_baseline.py` (schema nuevo) y `002_migracion_datos.py` (script Python que lee la BD vieja y puebla la nueva con UPSERT). La primera es DDL puro, la segunda es un data migration reversible. Miguel debe validar el script antes de correrlo en producción.

---

## 4. Mapping de tablas viejas → nuevas

| Tabla vieja | Fila vieja | Fila nueva | Notas |
|---|---|---|---|
| `Abogados` | Todas las 74 filas | `abogados` con `cedula` derivada de… ¿ninguna columna existente? | Hay que preguntar a Miguel de dónde sale la cédula. Riesgo: la `Id_Abogado` no es cédula. |
| `Helena` | Cada proceso | `procesos` | `Abogado` (texto) se resuelve a `cedula_abogado_activo` vía join con `Abogados.Nombres` fuzzy — mismo problema de `Vista_Abogados_Faltantes` |
| `Data_Proceso` | Todos los campos NO 0% | `procesos.helena_tema, subtema, apoderado_contraparte, secretaria_generadora, cuantia` | Merge into `procesos` |
| `Apoderados` | Todas | `asignaciones` con `estado="Activo"` | Deduplica por `(numero_proceso, identificacion, fecha_asignacion)` |
| `Expediente_Helena` | Todas | `documentos` | Deduplica por `(numero_proceso, link)` |
| `current_user` | 1 fila | (eliminada) | Ya no se usa |
| `Folder` | 1 fila | Se conserva | No es de Helena |

---

## 5. Seguridad

### 5.1 Basic Auth outbound (nosotros → Helena)

Credenciales guardadas en **keyring** con servicio `Helena.API.Medellin` (nuevo namespace, no reutilizar el del RPA para separar responsabilidades). Nunca en `.env` versionado, nunca en logs. El cliente HTTP se construye así:

```python
# app/infrastructure/helena/http_gateway.py
import keyring, base64, httpx

def _basic_auth_header() -> dict[str, str]:
    user = keyring.get_password("Helena.API.Medellin", "username")
    pwd  = keyring.get_password("Helena.API.Medellin", user)
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return {"Authorization": f"Basic {token}"}

class HelenaHttpGateway(HelenaGatewayPort):
    def __init__(self, base_url: str, timeout_s: float = 60.0):
        self._client = httpx.AsyncClient(
            base_url=base_url, timeout=timeout_s,
            headers=_basic_auth_header(),
            transport=httpx.AsyncHTTPTransport(retries=3),
        )
    async def get_expediente(self, np: str) -> ExpedienteRaw: ...
    async def get_sabana(self, cedula: str, desde=None, hasta=None) -> list[SabanaItemRaw]: ...
```

### 5.2 Rate limiting outbound

`httpx` + `tenacity` con backoff exponencial y jitter (mismo patrón del `Update_Helena_API.py` v3). Cap de 8 workers concurrentes hacia Helena.

### 5.3 Inbound (Desidia → nosotros)

Bind sólo en `127.0.0.1`. Ningún firewall externo puede alcanzar. Verificación mínima del header `X-Desidia-Client`. Cero PII en logs (usar `structlog` con procesador que redacta cédulas: `[REDACTED:cedula]`).

### 5.4 Ley 1581 (Habeas Data)

Loggear qué cédula consulta qué proceso y cuándo. Tabla `audit_log` con: `timestamp, usuario_local, endpoint, numero_proceso_consultado, cedula_consultada, ip_origen(=127.0.0.1)`. Retención 5 años.

---

## 6. Errores tipados + mapeo HTTP

```python
# app/domain/exceptions.py
class DesidiaAPIError(Exception):
    codigo: str
    http_status: int
    detalle: str

class ProcesoNoEncontrado(DesidiaAPIError):
    codigo = "PROCESO_NO_ENCONTRADO"; http_status = 404
class NumeroProcesoInvalido(DesidiaAPIError):
    codigo = "NUMERO_PROCESO_INVALIDO"; http_status = 422
class CedulaInvalida(DesidiaAPIError):
    codigo = "CEDULA_INVALIDA"; http_status = 422
class HelenaUnavailable(DesidiaAPIError):
    codigo = "HELENA_UNAVAILABLE"; http_status = 502
class HelenaTimeout(DesidiaAPIError):
    codigo = "HELENA_TIMEOUT"; http_status = 504
class SyncYaEnCurso(DesidiaAPIError):
    codigo = "SYNC_YA_EN_CURSO"; http_status = 409

# Handler global en app/interfaces/http/errors.py convierte a JSON estándar:
# { "error": { "codigo": "...", "detalle": "...", "trace_id": "..." } }
```

---

## 7. Observabilidad

`structlog` con contexto de request (`trace_id` generado por middleware, `endpoint`, `duration_ms`, `status_code`). Log a archivo rotativo `logs/api_YYYY-MM-DD.log` (rotación diaria, 30 días de retención). Salida legible en consola durante desarrollo, JSON en producción. Sin PII: cédulas y nombres pasan por processor de redacción.

Métricas mínimas: contador por endpoint, latencia p50/p95, tasa de error hacia Helena. Expuestas en `GET /api/v1/metrics` (Prometheus-compatible si algún día levantamos Prom, pero por ahora sólo consulta manual).

---

## 8. Estrategia de tests (pirámide)

```
                  ┌────────┐
                  │  E2E   │  4-6 tests: TestClient + FakeHelenaGateway
                  └────────┘  Happy path, error path, sync completo
                ┌────────────┐
                │Integración │  ~15 tests: repos contra SQLite in-memory
                └────────────┘  Alembic migrations, UPSERT, JOINs
              ┌────────────────┐
              │    Unitarios   │  ~40 tests: Domain + Application
              └────────────────┘  Puros, sin IO, con mocks de puertos
```

Herramientas: `pytest`, `pytest-asyncio`, `pytest-cov`, `hypothesis` (para property-based en validación de radicados). Cobertura objetivo: **≥80% en domain/, ≥70% en application/, ≥50% global**. CI en local con `pre-commit` (black, ruff, mypy strict).

---

## 9. Roadmap — Fase 5

### 9.1 Vista general

```
Jue 2  Vie 3   Sab 4   Dom 5   Lun 6   Mar 7   Mié 8
[0]    [1]     [2]     [3]     [4]     [5]     [6]
Setup  Dominio Persist HTTP    Cliente E2E     Pruebas
scfold app     encia   +Auth   Helena  +sync   finales
       (mock)  +migra  +errors real    +boot   +docs
```

Buffer del día 6 (Mié 8): sólo pruebas finales, ajustes menores y documentación de entrega. Objetivo firme.

### 9.2 Día 0 — Jueves 2 (esta noche, después de la reunión)

**Objetivo:** dejar el proyecto listo para arrancar mañana temprano. 2-3 horas de trabajo.

Crear repo git. Scaffold estructura de carpetas del §4 del alto nivel. `pyproject.toml` con dependencias: `fastapi, uvicorn[standard], pydantic-settings, sqlalchemy>=2.0, aiosqlite, alembic, httpx, tenacity, keyring, structlog, python-dotenv, pytest, pytest-asyncio, pytest-cov, black, ruff, mypy`. Crear `app/main.py` con un `GET /health` que responda `{"ok": true}`. Correr `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` y validar. Configurar `pre-commit`. Primer commit: `chore: scaffold inicial`.

**Entregable:** proyecto arranca y responde a health.
**Riesgo:** ninguno. Buffer disponible.

### 9.3 Día 1 — Viernes 3 — Dominio + Application (con mock)

**Objetivo:** toda la lógica de negocio escrita y testeada sin depender de Helena ni de la BD.

Modelar `Proceso`, `Apoderado`, `Documento`, `Abogado`, `Asignacion` en `app/domain/entities/` como dataclasses inmutables con validaciones. Reglas en `app/domain/rules/asignaciones.py` (regla de "asignación activa = fecha_fin is None"). Puertos en `app/domain/ports/`: `HelenaGateway`, `ProcesoRepository`, `AbogadoRepository`, `SyncJobRepository`. Use-cases en `app/application/use_cases/`: `GetExpediente`, `SyncSabana`, `Bootstrap`. Implementación `FakeHelenaGateway` que genera datos deterministas para tests. Tests unitarios en `tests/unit/`: >30 tests, cobertura >85% de `domain/`.

**Entregable:** `pytest tests/unit -v` verde. Nada corre contra HTTP ni SQLite todavía.
**Riesgo:** subestimar la complejidad del use-case `SyncSabana` (upsert + detección de cambios). Mitigación: escribir el test primero (TDD) para forzar diseño simple.

### 9.4 Día 2 — Sábado 4 — Persistencia + Migraciones

**Objetivo:** SQLAlchemy models + repositorios reales + Alembic funcionando + script de migración de datos.

Modelos SQLAlchemy del §3.2. Configuración `app/infrastructure/persistence/database.py` con engine async, session factory, dependency `get_db()`. Repositorios en `app/infrastructure/persistence/repositories/` implementando los puertos. UPSERT usando `INSERT ... ON CONFLICT` de SQLite (documentado). Alembic init: migración `001_baseline`. Segunda migración `002_datos_iniciales` que lee `C:\RPA\Inventario\gestion_juridica.db` (BD vieja) y puebla la nueva con UPSERT. **Correr contra copia** de la BD real. Tests de integración: repos contra SQLite in-memory, verificación de UPSERT idempotente. >15 tests.

**Entregable:** `alembic upgrade head` corre limpio y la nueva BD tiene los ~468K registros migrados de las 4 tablas Helena. Tests de integración verde.
**Riesgo alto:** el script `002` puede tardar y romperse. Mitigación: hacerlo por chunks de 500 (mismo patrón `Update_Helena_API.py`), transaccional por chunk. Miguel valida el script antes de ejecutarlo en real.

### 9.5 Día 3 — Domingo 5 — HTTP layer + Auth + Errores

**Objetivo:** exponer los endpoints del §1, con contratos Pydantic validados y auth outbound configurada.

Routers `expediente.py`, `sabana.py`, `health.py`. Schemas Pydantic v2 en `app/interfaces/http/schemas/`. Dependencies (`get_db`, `get_helena_gateway`, `get_use_cases`). Exception handlers globales que convierten `DesidiaAPIError` → JSON. Middleware de logging (`trace_id`, duration). Configuración `structlog`. `keyring` setup para credenciales Helena — script `scripts/setup_credentials.py` que Miguel corre una vez para meter user/pwd. Verificación `X-Desidia-Client`. Tests E2E con `TestClient` + `FakeHelenaGateway`: happy path expediente, 404, 502, sync ok, 409 concurrente. >6 tests E2E.

**Entregable:** `curl http://127.0.0.1:8000/api/v1/expediente/{np}` funciona contra el mock. Swagger UI en `/docs`.
**Riesgo:** Erik entrega su documento el viernes en la mañana pero **no** el servicio andando. Impacto: llegamos al lunes sin poder conectar a real. Mitigación: la app ya funciona 100% con el fake — no bloqueamos.

### 9.6 Día 4 — Lunes 6 — Cliente real hacia Helena

**Objetivo:** intercambiar `FakeHelenaGateway` por `HelenaHttpGateway`.

Implementar `HelenaHttpGateway` con `httpx` async, `tenacity` (retry con backoff exponencial), `keyring` para basic auth, timeouts explícitos. Adapter `helena/schemas.py` que mapea la respuesta cruda (con `primero/segundo/tercero` si Erik la hereda) a `ExpedienteRaw` limpia. Tests de contrato usando `respx` o `httpx.MockTransport` para stubear las respuestas de Helena y verificar mapping. Configurable por env var `HELENA_BASE_URL` para poder apuntar a QA vs producción. Correr una vez contra el servicio real de Erik (si está listo) y ajustar mapping.

**Entregable:** un `GET /api/v1/expediente/{np}` contra un proceso real retorna datos correctos. Un `POST /sabana/sync` con la cédula de Luis Alfredo Londoño trae sus procesos y los persiste.
**Riesgo crítico:** el servicio de Erik puede diferir del contrato inferido. Mitigación: aislamos el impacto en `helena/http_gateway.py` + `helena/schemas.py`. Domain y Application no se tocan. Tiempo de reacción estimado: 3-4 horas si el desalineamiento es moderado.

### 9.7 Día 5 — Martes 7 — Bootstrap + integración con Desidia + observabilidad

**Objetivo:** flujo end-to-end funcionando en el equipo de un abogado real.

Endpoint `POST /api/v1/sabana/bootstrap` con streaming SSE, chunking, y reporte de progreso. `Iniciar_ControlDesidia.bat` modificado para lanzar `uvicorn` como servicio en background antes de arrancar `main2.py`. Modificar 1 sola función en `main2.py` de Desidia (Miguel te guía) para que apunte a `http://127.0.0.1:8000` en vez de a Playwright — sólo para el path de expediente, sin tocar SAMAI ni sentencias. Logging integrado. Prueba end-to-end en un equipo real (idealmente el de un abogado piloto). Métricas de latencia p50/p95.

**Entregable:** bootstrap de un abogado corre en <5 min y persiste 100% de sus procesos. Consulta de expediente en Desidia funciona y no toca Playwright.
**Riesgo medio:** modificar `main2.py` puede desatar efectos colaterales. Mitigación: sólo tocamos la función que hoy dispara `Update_Helena_API.py`. Miguel hace code review antes del merge.

### 9.8 Día 6 — Miércoles 8 — Pruebas finales + entrega

**Objetivo:** buffer duro. Solo pruebas y polish. Nada de features nuevas.

Test suite completa en verde. `pytest --cov` sube reporte. Test de carga liviano: 100 requests seguidos a `/expediente/{np}` en un thread pool de 5 (simula los 5 usuarios reales). Documentación de entrega: README con arranque, README con arquitectura (`docs/architecture.md`), notas de operación para Miguel (`docs/runbook.md`). Grabar demo de 5 minutos. Handoff a Miguel: sesión de 1 hora explicando estructura, dónde tocar para cambios comunes, cómo debuggear. Backup de todo en un branch `entrega/v1.0` firmado por commit tag.

**Entregable:** proyecto entregado, documentado, con tests, y con Miguel capacitado para mantenerlo.

---

## 10. Riesgos consolidados + mitigaciones

| # | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R1 | Erik entrega los servicios tarde o incompletos | Alta | Alto | FakeHelenaGateway desde día 1. Bloqueamos sólo Día 4 en adelante. |
| R2 | Contrato de Erik difiere de lo inferido | Media | Medio | Adapter aislado en `helena/schemas.py`. Impacto <4h de refactor. |
| R3 | Migración de datos (002) rompe la BD vieja | Baja | Muy Alto | Trabajar sobre copia. Miguel valida script. Rollback documentado. |
| R4 | Modificar `main2.py` desestabiliza Desidia | Media | Alto | Cambio quirúrgico en 1 función. Feature flag para volver al viejo path. |
| R5 | Cédula del abogado no está en el catálogo `Abogados` viejo | Alta | Medio | Preguntar a Miguel de dónde sale la cédula HOY. Si no existe, se resuelve en migración manual con `Vista_Abogados_Faltantes`. |
| R6 | Ley 1581: consumo sin control de acceso auditado | Media | Alto legal | Tabla `audit_log` desde día 3. No consumir datos sin registrar. |
| R7 | El fin de semana no logras trabajar por familia/salud | Media | Alto | Documentar cada día lo hecho para permitir a Miguel retomar si algo pasa. |

---

## 11. Preguntas abiertas para Miguel / Erik (contestar antes de Lunes)

1. **¿La cédula del abogado está en la tabla `Abogados` actual?** Si no está, ¿cómo la conseguimos? (¿campo `TP` es tarjeta profesional o cédula?)
2. **¿Erik expone la cédula del apoderado en la sábana?** (crítico para el mapping)
3. **¿La URL base final de los servicios de Erik?** (para configurar `HELENA_BASE_URL`)
4. **¿Los formatos de fecha en la respuesta de Erik?** ISO 8601 con TZ, `dd/MM/yyyy`, epoch millis…
5. **¿TablaDiaHabil / TablaFestivos vienen de Helena o se administran local?** (Erik dijo que no sabía)
6. **¿SAMAI queda 100% fuera de esta API, verdad?** Confirmar.
7. **¿Escritura de vuelta desde Desidia → Helena?** Sólo se enunció ("estructurar antes de enviar"), no se diseñó. ¿Entra en v1 o v2?
8. **¿Requiere Compliance/Habeas Data validar la tabla `audit_log`?** Consultar con Leidy.

---

## 12. Checklist de definición de terminado (DoD) por endpoint

- [ ] Contrato documentado en OpenAPI (`/docs`)
- [ ] Pydantic schema para request y response
- [ ] Test unitario del use-case (mock gateway + mock repo)
- [ ] Test de integración del repo
- [ ] Test E2E con TestClient + FakeGateway
- [ ] Excepción tipada + status HTTP correcto
- [ ] Log estructurado (con trace_id, sin PII cruda)
- [ ] Entrada en `audit_log` cuando aplica
- [ ] Métrica de latencia registrada
- [ ] Ejemplo de llamada en README

---

## 13. Convenciones de commit

`type(scope): mensaje corto` — Conventional Commits. Types: `feat`, `fix`, `test`, `refactor`, `docs`, `chore`, `build`. Ejemplos: `feat(sabana): endpoint POST /sabana/sync con validación de cédula`, `test(domain): reglas de asignación con hypothesis`.

---

*Fin del documento. Este archivo es el norte del proyecto de aquí al miércoles 8. Cualquier decisión de diseño que se desvíe de aquí queda registrada en `docs/adr/`.*
