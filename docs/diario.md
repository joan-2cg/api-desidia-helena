# Diario del proyecto

Bitácora día por día. Se actualiza al final de cada jornada con
`/diario` o al final de una sesión productiva con `/update-docs`.

---

## 2 jul 2026 — Jueves (Día 0)

**Hecho:**
- Reunión de definición 20:07 (1h 0m 58s). Acordado: 2 servicios REST del lado Helena (Erik), API intermedia local del lado Desidia (Joan + mentoría de Miguel), Basic Auth por request en header, deploy local por equipo bajo 127.0.0.1.
- Elaborado análisis funcional oficial (`docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx`) con 12 secciones, 12 RF, 11 RNF, 10 RN, 8 actores, 3 flujos, 10 riesgos y recomendaciones técnicas.
- Elaborado diseño técnico detallado (`docs/reference/Diseno_API_Integracion_Helena_Desidia.md`) con contratos, schema SQLAlchemy, seguridad, roadmap.

**Pendiente para viernes:**
- Correo formal Rey → Edwin para autorizar horas extra de Erik.
- Mensaje a Miguel con las 4 preguntas urgentes: cédula del abogado en tabla Abogados, campo TP, TablaDiaHabil/Festivos, confirmación SAMAI fuera.
- Setup del proyecto + scaffold.

**Bloqueadores:** ninguno crítico.

---

## 3 jul 2026 — Viernes (Día 1)

**Hecho:**
- Scaffold Clean Architecture completo (13 subdirectorios, ~60 archivos Python).
- Modelos SQLAlchemy con schema reestructurado en `app/infrastructure/persistence/models.py`: 6 tablas (`abogados`, `procesos`, `asignaciones`, `documentos`, `sync_jobs`, `audit_log`) con FKs declaradas, fechas timezone-aware, `Numeric(18,2)` para cuantía.
- Alembic configurado con `render_as_batch=True` (obligatorio para SQLite).
- `FakeHelenaGateway` con procesos de ejemplo determinísticos.
- Endpoints `/health` y `/api/v1/expediente/{np}` funcionando end-to-end contra el fake.
- 11 tests verdes: 4 unit domain (reglas asignaciones) + 4 unit application (get_expediente) + 3 e2e (health + expediente).
- Logging estructurado con `structlog` + redacción de PII (cédulas y correos enmascarados).
- Excepciones tipadas (`DesidiaAPIError` + 8 subclases) con mapping HTTP.
- Documentación densa: CLAUDE.md raíz (315 líneas), 11 CLAUDE.md por carpeta, 9 slash commands, glossary, runbook, 2 ADRs base.

**Pendiente para sábado:**
- Ampliar `FakeHelenaGateway` con casos de borde (procesos finalizados, multiapoderados, sin apoderado activo).
- Escribir `scripts/migrate_legacy_data.py` (Miguel revisa antes de correrlo real).
- Si llegó contrato de Erik: comparar contra `helena/schemas.py` y ajustar.

**Bloqueadores:** aguardando respuesta de Erik (compromiso 10 AM) y Miguel (4 preguntas urgentes).

**Métricas:** 11/11 tests verdes, cobertura pendiente medir tras `pip install`.

---
