# Diario del proyecto

Bitácora día por día del desarrollo. Se actualiza al final de cada jornada con el slash command `/diario` de Claude Code, o al final de una sesión productiva con `/update-docs`.

## Cómo leer este archivo

- Cada día del roadmap tiene su entrada con secciones **Hecho**, **Pendiente**, **Bloqueadores**, **Métricas** y **Notas**.
- Las decisiones arquitectónicas grandes viven en `docs/adr/`, no aquí.
- Los cambios versionados y agrupados por release viven en `CHANGELOG.md`.
- Este archivo es operativo y personal — cuenta el "cómo se sintió" cada día y los detalles operativos.

## Convención de escritura

- **Fecha:** formato ISO `YYYY-MM-DD` en el encabezado, más día de la semana y "Día N del roadmap".
- **Hecho:** verbos en pretérito. Un bullet por acción concreta. Enlace al archivo cuando aplique.
- **Pendiente:** verbos en infinitivo. Estimado de tiempo si es una tarea grande.
- **Bloqueadores:** cada uno cita el ID (`P-XX` de pregunta abierta o `R-XX` de riesgo del CLAUDE.md §14 / §13).
- **Métricas:** siempre presentes. Si no hay tests corridos, poner "Tests: no ejecutados hoy".
- **Notas:** narrativa personal libre. Contexto, sensaciones, cambios de humor del equipo.

## Índice

- [Día 0 — 2 jul 2026 — Jueves](#2026-07-02--jueves-día-0)
- [Día 1 — 3 jul 2026 — Viernes](#2026-07-03--viernes-día-1)

---

## 2026-07-02 — Jueves (Día 0)

### Hecho

- Reunión de definición 20:07 (1h 0m 58s) con Erik, Fabián, Rey, Leidy, Miguel. Acordado: 2 servicios REST del lado Helena (Erik), API intermedia local del lado Desidia (Joan + mentoría de Miguel), Basic Auth por request en header, deploy local por equipo bajo 127.0.0.1.
- Elaborado análisis funcional oficial (`docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx`) con 12 secciones: 12 RF, 11 RNF, 10 RN, 8 actores, 3 flujos, 10 riesgos y recomendaciones técnicas.
- Elaborado diseño técnico detallado (`docs/reference/Diseno_API_Integracion_Helena_Desidia.md`) con contratos, schema SQLAlchemy, seguridad, roadmap.

### Pendiente para viernes

- Correo formal Rey → Edwin para autorizar horas extra de Erik.
- Mensaje a Miguel con las 4 preguntas urgentes: cédula del abogado en tabla `Abogados`, campo `TP`, `TablaDiaHabil`/`Festivos`, confirmación SAMAI fuera.
- Setup del proyecto + scaffold Clean Architecture.

### Bloqueadores

- **Ninguno** crítico.

### Métricas

- Tests: no ejecutados hoy (proyecto sin código aún).
- Commits del día: 0 (no había repo).
- Archivos tocados: 3 documentos generados en `docs/reference/`.
- Nuevos ADRs: ninguno (se registran el viernes tras el scaffold).
- LOC en `app/`: 0.

### Notas

Reunión tensa por el plazo. Erik pidió respaldo escrito a Rey para trabajar el fin de semana. La decisión de Basic Auth por request quedó como deuda técnica temporal — Fabián lo aceptó por escenario controlado (5 equipos, ejecutable local por equipo).

---

## 2026-07-03 — Viernes (Día 1)

### Hecho

- Scaffold Clean Architecture completo: 4 capas (`domain`, `application`, `infrastructure`, `interfaces`), 59 archivos Python.
- Modelos SQLAlchemy con schema reestructurado en `app/infrastructure/persistence/models.py`: 6 tablas (`abogados`, `procesos`, `asignaciones`, `documentos`, `sync_jobs`, `audit_log`) con FKs declaradas, fechas timezone-aware, `Numeric(18,2)` para cuantía, sin columnas muertas.
- Alembic configurado con `render_as_batch=True` (obligatorio para SQLite).
- `FakeHelenaGateway` con procesos de ejemplo determinísticos (`NP-DEMO-001` y `NP-DEMO-002`).
- Endpoints `/health` y `/api/v1/expediente/{np}` funcionando end-to-end contra el fake.
- 11 tests verdes: 4 unit domain (reglas asignaciones) + 4 unit application (get_expediente) + 3 e2e (health + expediente).
- Logging estructurado con `structlog` + redacción de PII (cédulas y correos enmascarados).
- Excepciones tipadas (`DesidiaAPIError` + 8 subclases) con mapping HTTP en `app/interfaces/http/errors.py`.
- Documentación densa: `CLAUDE.md` raíz (315 líneas), 10 `CLAUDE.md` por capa, 9 slash commands en `.claude/commands/`, `docs/architecture.md`, `docs/glossary.md`, `docs/runbook.md`, `CONTRIBUTING.md`, `LICENSE`, 5 ADRs (0001 ACL, 0002 SQLite, 0003 Basic Auth, 0004 Sync por fecha, 0005 Solo procesos en gestión).

### Pendiente para sábado

- Ampliar `FakeHelenaGateway` con casos de borde: procesos finalizados (validar RF-07), procesos con múltiples asignaciones históricas (validar RN-05), procesos sin apoderado activo.
- Escribir `scripts/migrate_legacy_data.py` (chunks de 500, idempotente). Miguel debe validar el script antes de correrlo sobre BD real (R-06). Estimado 3-4h.
- Si llegó el contrato de Erik: comparar contra `app/infrastructure/helena/schemas.py` y ajustar el adapter.
- Crear repo GitHub, subir scaffold a `main`, crear `develop`, protecciones.

### Bloqueadores

- ⚠️ **P-01 y P-02** (Miguel): confirmar dónde vive la cédula del abogado y el significado del campo `TP`. Impacta script de migración legacy del Día 2.
- ⚠️ **P-03 y P-04** (Erik): URL base final y formato de fechas de los servicios. Impacta cliente HTTP real del Día 4.
- ⚠️ **R-09** (Rey): correo formal a Edwin autorizando horas extra de Erik.

### Métricas

- Tests: 11/11 ✅ (cobertura: pendiente medir tras `pip install`).
- Commits del día: 0 (repo se sube este mismo viernes en la tarde).
- Archivos tocados: 59 archivos Python + 33 archivos Markdown de documentación.
- Nuevos ADRs: 0001, 0002, 0003, 0004, 0005 (línea base completa).
- LOC en `app/`: 1.646.

### Notas

Trabajo realizado casi en su totalidad con asistencia de Claude (Cowork mode). El scaffold refleja las decisiones tomadas en la reunión + interpretaciones documentadas en los ADRs. Falta el `git init` — se hace hoy mismo antes de cerrar el día. La estrategia de branching acordada es GitHub Flow simplificado: `main` (scaffold + release final) + `develop` (desarrollo diario), sin feature branches intermedias por el volumen de la operación en 6 días.

---

## 2026-07-06 — Lunes (Día 4)

### Hecho

- Generada y aplicada la migración baseline de Alembic: `app/infrastructure/persistence/migrations/versions/bf5af917a23e_baseline_schema_reestructurado.py` — creadas las 6 tablas nuevas en `data/api_desidia.db`.
- Implementado `scripts/migrate_legacy_data.py` completo, dividido en el paquete `scripts/migrate_legacy/` (`abogados.py`, `procesos.py`, `asignaciones.py`, `documentos.py`, `parsing.py`, `db.py`, `reporte.py`) para mantener cada archivo corto.
- Corrida la migración real completa contra la copia de `gestion_juridica.db`: 195 abogados, 7.443 procesos (filtrados por RN-04), 14.825 asignaciones, 134.575 documentos. Verificada idempotencia (dos corridas consecutivas, mismo resultado).
- Corregido bug de transacción ambigua en modo `--dry-run` (`engine.begin()` + rollback manual podía dejar filas fantasma) — reescrito en `scripts/migrate_legacy/db.py::ejecutar()` con commit/rollback explícito.
- Corregidos dos bugs de ejecución real: los scripts no funcionaban si se invocaban desde una carpeta distinta a la raíz (`sys.path` y rutas relativas); ahora ambos (`migrate_legacy_data.py`, `setup_credentials.py`) se anclan a la raíz del proyecto y muestran un mensaje claro si falta activar el entorno virtual.
- Agregados 5 tests de integración: `tests/integration/test_migrate_legacy.py`, con una BD legada sintética (no la real de 432 MB).
- Control de calidad estricto aplicado sobre `scripts/`: `ruff`, `black`, `mypy --strict` sin errores.
- Hallazgos reales documentados directamente en el código: el vocabulario real de `Helena.Estado` no coincide con lo asumido en ADR-0005 (es `gestión`/`cerrado`/`cobro`/`pago`/`finalización proceso`, no `Finalizado`/`Archivado`/`Terminado`); `Apoderados.Fecha_Asignacion` mezcla formatos `dd/mm/yyyy` (58.378 filas) y `yyyy-mm-dd` (5 filas); indicio de que `Abogados.TP` es tarjeta profesional y no cédula (por longitud de dígitos, sin confirmar con Miguel).
- Diagrama entidad-relación construido y publicado como artifact visual; corregido después de detectar que el cálculo de alto de las tarjetas recortaba filas (`asignaciones.estado`, `documentos.nombre_archivo` no se veían, aunque sí estaban en la BD).
- Recuperados `docs/diario.md` y `CHANGELOG.md` (habían desaparecido) y recreado `docs/GUIA_CLAUDE_CODE.md`.
- Preparadas las preguntas para la reunión de entendimiento con Erik, a partir de su correo del domingo (2 servicios REST ya funcionales, servicio de archivos al 80%, sin contrato escrito formal — solo reunión en vivo).

### Pendiente para el próximo día de trabajo

- Middleware de `audit_log` (Ley 1581, RNF-07) — archivo `app/interfaces/http/middleware.py` (no existe todavía).
- Ampliar los exception handlers globales en `app/interfaces/http/errors.py`.
- Crear ADR formal sobre el vocabulario real de "gestión" y reconciliarlo con `Proceso.esta_en_gestion()` (ADR-0005).
- Confirmar con Miguel las 5 cédulas reales del equipo (4 abogados + 1 técnico) para filtrar el catálogo de 195 identidades migradas hoy.
- Coordinar con Miguel la revisión del script y una ventana de corte real hacia el `gestion_juridica.db` compartido con Desidia — hoy la migración vive solo en `data/api_desidia.db` (BD de desarrollo separada, decisión correcta para esta etapa, ver D-12).
- Agendar y realizar la reunión de entendimiento con Erik (preguntas ya preparadas).

### Bloqueadores

- ⚠️ **P-01/P-02** (Miguel) — parcialmente iluminado hoy (indicio de que `TP` es tarjeta profesional, no cédula), pero sin confirmación oficial. Bloquea completar `abogados.tarjeta_profesional`, `correo`, `genero` (quedaron vacíos en la migración de hoy).
- ⚠️ **P-03/P-04** (Erik) — sin la reunión de entendimiento, no se puede validar si el vocabulario "gestión" y el formato de fechas se mantienen en el servicio en vivo.
- ⚠️ **Nuevo** — filtro de abogados internos vs. terceros en el catálogo migrado (195 identidades incluyen apoderados de contraparte y personas fuera del equipo actual). Depende de Miguel.
- ⚠️ **Nuevo** — corte real de la migración hacia el archivo compartido con Desidia sigue pendiente (D-12). Requiere backup + ventana sin Desidia activo + revisión de Miguel.

### Métricas

- Tests: 17/17 ✅ (cobertura: 78%).
- Commits del día: 2 (`d0fe059 docs(contributing)...`, `d830246 feat(persistence): aplicar migración baseline y migrar datos legacy reales`).
- Archivos tocados: 11 en `scripts/` (paquete `migrate_legacy/` completo + entrypoint + `setup_credentials.py`), 1 test de integración nuevo, 1 migración Alembic nueva.
- Nuevos ADRs: ninguno todavía (pendiente el del vocabulario "gestión").
- LOC en `app/`: 1.729 (+83 vs. reporte del Día 1, 1.646).
- LOC en `scripts/`: 683 (no se medía antes).

### Notas

Esta entrada cubre trabajo que en el roadmap original (`CLAUDE.md` §12) correspondía al Día 2 (sábado 4 jul) — persistencia real + migración legacy — pero se completó hoy, lunes. No se generaron entradas de diario separadas para el Día 2 ni el Día 3 (domingo) — quedó ese hueco en la bitácora. Si la fecha de entrega sigue siendo el miércoles 8 de julio, el roadmap de §12 necesita una revisión honesta: quedan menos días de los presupuestados originalmente para el Día 3 (HTTP + auth + observabilidad), Día 4 (cliente real Helena) y Día 5 (bootstrap + integración Desidia). Vale la pena conversarlo con Miguel y Rey antes de seguir asumiendo el calendario original sin ajustar.

---
