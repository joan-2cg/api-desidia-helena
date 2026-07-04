# Glosario

> Última actualización: 3 jul 2026

Glosario del dominio jurídico + términos técnicos usados en este proyecto. Ante duda de vocabulario en una reunión, un ADR o un PR, consultar aquí antes de asumir.

---

## Dominio jurídico (Colombia)

**Abogado.** Profesional del derecho titular de tarjeta profesional. En este contexto, un servidor público de la Subsecretaría de Defensa que gestiona procesos judiciales en representación de la Alcaldía. En nuestra V1 son cuatro abogados con tercería más un técnico administrativo.

**Actuación.** Cada movimiento oficial en un proceso judicial: notificaciones, audiencias, autos, sentencias, archivos, admisiones. En Desidia se persisten en la tabla `Actuaciones`. **No provienen de Helena** — vienen de la Rama Judicial vía SAMAI o de la web pública de la Rama.

**Apoderado.** Representante legal formal de una parte en un proceso. En Desidia hoy hay una tabla llamada `Apoderados` que, según Erik en la reunión, en realidad modela **procesos asignados a abogados**, no apoderados. Se reestructura en esta versión (ver `docs/adr/0001-anti-corruption-layer.md`).

**Apoderado contraparte.** Abogado que representa a la otra parte (el demandante o demandado según sea el caso). Es un dato descriptivo, no relacional.

**Bandeja.** En el portal Helena, la lista de procesos filtrados por un criterio (por tipo, por usuario, por estado). El endpoint viejo `action=getBandeja&idTipo={16|17|18}` retornaba las bandejas de Demandas, Tutelas y Conciliaciones respectivamente.

**Cédula.** Cédula de ciudadanía colombiana. Documento único de identificación. En este proyecto la cédula del abogado (no el nombre) es la llave estable para consultar la sábana (regla de negocio RN-06, decisión de Erik 42:56).

**Conciliación.** Proceso alternativo de resolución de conflictos. En el portal Helena tiene `idTipo=18`.

**Cuantía.** Monto económico involucrado en un proceso. Impacta jurisdicción y trámite. En la BD antigua se almacenaba como `TEXT`; en la nueva pasa a `Numeric(18, 2)`.

**Demanda.** Proceso judicial inicial. En Helena tiene `idTipo=16`.

**Despacho.** Autoridad judicial que conoce un proceso: juzgado, tribunal, consejo. Ejemplos: "Juzgado 01 Civil del Circuito de Medellín", "Consejo de Estado — Sección Segunda", "Juzgado Administrativo de Medellín".

**Expediente.** Conjunto de documentos que componen un proceso judicial. En este proyecto lo modelamos como `Proceso` + lista embebida de `Documento` + lista embebida de `Apoderado`.

**Fecha de asignación.** Momento en que un proceso se asigna a un abogado responsable. Es el cursor de sincronización que Miguel definió (RN-07, 44:29). No confundir con fecha de creación del proceso ni fecha de radicación.

**Fecha de registro.** Momento en que un proceso se registró en Helena. Diferente de fecha de asignación (esta última puede cambiar).

**Instancia.** Etapa de un proceso judicial (primera instancia, segunda instancia, casación). En Desidia se persiste en la tabla `Instancias`, alimentada por SAMAI (**no** por Helena).

**Notificación.** Acto de comunicación oficial de una actuación a una parte. Tiene fecha específica que puede diferir de la fecha del acto.

**Poderdante.** Parte que otorga el poder al apoderado.

**Ponente.** Magistrado o juez que redacta la providencia principal del proceso. Aplica principalmente en instancias colegiadas.

**Proceso judicial.** Trámite ante autoridad judicial. Se identifica por su **número de proceso** (radicado) — 23 dígitos siguiendo el estándar del Consejo Superior de la Judicatura. En este proyecto es la entidad raíz del dominio.

**Radicación.** Acto de presentar un documento ante un despacho. Genera un número de radicación (diferente al número de proceso).

**Radicado.** Sinónimo funcional de "número de proceso" en la conversación con Miguel y Erik. Ver reunión 40:19 y 40:27.

**Rama Judicial.** Poder judicial de Colombia. Fuente real de las actuaciones que hoy se scrapean. Fuera del alcance de esta API.

**Sábana.** Lista plana de procesos con todos sus campos aplanados 1×1. Es como Erik llama a la respuesta del segundo servicio REST. "Una sábana lo más plana que se pueda, que sea de uno por uno" (23:13).

**SAMAI.** Sistema del Consejo de Estado colombiano donde se registran actuaciones de procesos ante la jurisdicción contencioso-administrativa. Desidia lo scrapea directamente hoy. **Fuera del alcance de esta API.**

**Secretaría generadora.** Área administrativa que originó el trámite dentro de la Alcaldía.

**Sentencia.** Decisión judicial que resuelve un proceso.

**Solicitante.** Parte que inicia el proceso (demandante, actor).

**Subsecretaría de Defensa.** Dependencia de la Alcaldía de Medellín responsable de la defensa jurídica de los intereses del municipio. Cliente final de este proyecto.

**Sustitución.** Cambio de un apoderado por otro en un proceso. En la BD nueva se modela como una nueva fila en `asignaciones` con estado `Sustituido` y `fecha_fin` en la anterior.

**Tarjeta profesional.** Documento que acredita habilitación para ejercer la abogacía. Emitido por el Consejo Superior de la Judicatura. En la BD vieja está en el campo `Abogados.TP`. **Pendiente confirmar con Miguel** si el `TP` es tarjeta o cédula (pregunta abierta #2).

**Tercería.** Contrato bajo el cual un abogado externo presta servicios profesionales a la Subsecretaría. Los cuatro abogados usuarios de Desidia trabajan bajo esta figura.

**Tutela.** Acción constitucional de protección de derechos fundamentales. En Helena tiene `idTipo=17`. Tiene reglas de plazo especiales (48 horas para fallar).

---

## Sistemas involucrados

**Aranda.** Sistema de gestión de tickets de servicio de la Alcaldía. Erik genera el ticket con Andrés (45:56).

**Desidia (Control Desidia).** Aplicación de escritorio PySide6 desarrollada por el equipo de Miguel para gestión jurídica interna. Corre local por equipo. Persiste en SQLite (`gestion_juridica.db`, ~432 MB, 1.48M registros).

**Helena.** Portal SAP NetWeaver operado por la Alcaldía. Es la fuente de verdad de los procesos judiciales que gestiona la Subsecretaría. Erik y su equipo (Centro de Competencias) construyen los servicios REST que consumimos.

**Mercurio.** No aparece en la reunión pero sí en `config.ini` del RPA como `mercurio_html`. Es el sistema documental de la Alcaldía. Fuera de alcance.

**Outlook.** Correo corporativo. Un flujo separado en Desidia procesa correos entrantes para alimentar la tabla `Sentencias`. Fuera de alcance.

**Playwright.** Framework de automatización de navegadores. Hoy Desidia lo usa para hacer login en Helena y consumir sus iView. **Este proyecto lo hace obsoleto.**

**RPA.** Robotic Process Automation. Nombre coloquial del paquete de scripts que hoy sincroniza Desidia con Helena, SAMAI, Rama Judicial y Outlook. Vive en `C:\RPA\`.

**SAP NetWeaver Portal.** Producto de SAP que sirve como framework de portales corporativos. Helena está construido sobre él. Los endpoints internos son "iViews" (`irj/servlet/prt/portal/prtroot/...`).

**Subsecretaría / Secretaría General.** Estructuras administrativas de la Alcaldía de Medellín. La Subsecretaría de Defensa es cliente; Secretaría General es donde vive el PMO (Leidy).

---

## Términos técnicos

**ACL (Anti-Corruption Layer).** Patrón de DDD. Capa de traducción entre dos sistemas con modelos distintos. Aquí es el paquete `app/infrastructure/helena/` que traduce el JSON crudo de Helena a nuestras entidades del dominio.

**ADR (Architecture Decision Record).** Documento corto que registra una decisión arquitectónica, su contexto y sus consecuencias. Viven en `docs/adr/NNNN-titulo.md`.

**Adapter.** Implementación concreta de un Port. Ejemplo: `HelenaHttpGateway` es un adapter del `HelenaGatewayPort`.

**Alembic.** Herramienta de migraciones de BD que acompaña a SQLAlchemy. Cada migración es un archivo Python en `app/infrastructure/persistence/migrations/versions/`.

**BA (Business Analyst).** Rol que traduce necesidades de negocio a requisitos.

**Basic Auth.** Esquema simple de autenticación HTTP: `Authorization: Basic <base64(user:pass)>`. Se transporta sobre HTTPS. Decidido en la reunión como temporal por plazo.

**Bootstrap.** Carga inicial de todos los procesos históricos de un abogado. Se ejecuta una vez por abogado onboardeado.

**C4 model.** Metodología para diagramas de arquitectura en cuatro niveles: Contexto, Contenedores, Componentes, Código. Ver `docs/architecture.md`.

**Chunk.** Lote de registros procesado en una transacción. En este proyecto usamos chunks de 500, patrón heredado del `Update_Helena_API.py` v3.

**Clean Architecture.** Estilo arquitectónico con capas concéntricas donde las dependencias apuntan hacia el centro (dominio). Robert C. Martin, 2012.

**Conventional Commits.** Convención de mensajes de commit `type(scope): message`. Ejemplos: `feat(sabana): endpoint POST`, `fix(auth): keyring null check`.

**DDD (Domain-Driven Design).** Enfoque de diseño centrado en el modelo del dominio. Eric Evans, 2003.

**Dependency Inversion.** Principio SOLID: las capas de alto nivel no dependen de las de bajo nivel; ambas dependen de abstracciones. Se implementa aquí con Protocols en Domain.

**FastAPI.** Framework web Python para APIs. Usa Pydantic para validación y genera docs OpenAPI automáticamente.

**FK (Foreign Key).** Llave foránea. Restricción de integridad referencial entre dos tablas.

**Gateway.** Objeto que abstrae un sistema externo. Aquí `HelenaGateway` (port) tiene dos adapters: `FakeHelenaGateway` para dev, `HelenaHttpGateway` para producción.

**httpx.** Cliente HTTP moderno para Python. Async nativo, compatible con `requests` en API.

**Idempotencia.** Propiedad de una operación cuyo resultado no cambia por ejecutarla múltiples veces. Aquí se logra con UPSERT.

**Keyring.** Almacén de credenciales del sistema operativo (Windows Credential Locker, macOS Keychain, Secret Service en Linux). Librería Python `keyring`.

**mypy.** Type checker estático para Python. En este proyecto corremos con `strict = true`.

**ORM (Object-Relational Mapper).** Traducción entre objetos y tablas relacionales. SQLAlchemy es un ORM.

**PII (Personally Identifiable Information).** Datos personales (cédula, correo, teléfono). Sujetos a Ley 1581 en Colombia.

**PK (Primary Key).** Llave primaria de una tabla.

**Port.** Interfaz abstracta que define un contrato con el mundo exterior. En Python se modela con `typing.Protocol`.

**Protocol.** Feature de Python 3.8+ para definir interfaces estructurales (duck typing tipado). Base de nuestros Ports.

**Pydantic.** Librería de validación de datos por tipos. V2 tiene un core en Rust para performance.

**QA (Quality Assurance).** Rol que asegura la calidad mediante pruebas.

**RN (regla de negocio).** Regla del dominio no técnica que debe respetarse. Enumeradas en el análisis funcional §6 con IDs `RN-01`, `RN-02`, etc.

**RF (requisito funcional).** Qué debe hacer el sistema. Enumerados en el análisis funcional §4 con IDs `RF-01`, etc.

**RNF (requisito no funcional).** Cualidad del sistema (seguridad, rendimiento, escalabilidad). Enumerados en el análisis funcional §5.

**ruff.** Linter Python ultra rápido escrito en Rust. Reemplaza flake8 + isort + pyupgrade + otros.

**Solution Architect.** Rol que diseña la arquitectura de la solución.

**SSE (Server-Sent Events).** Stream unidireccional HTTP para progreso de operaciones largas. Se usará en el endpoint bootstrap.

**structlog.** Librería de logging estructurado. Cada log es un dict serializable.

**tenacity.** Librería de retry con políticas configurables. Backoff exponencial, límite de intentos, filtros por tipo de excepción.

**Trace ID.** Identificador único por request para correlación de logs. En este proyecto lo genera un middleware al inicio.

**UAT (User Acceptance Testing).** Fase de pruebas de aceptación con el usuario final.

**UPSERT.** Operación INSERT ... ON CONFLICT DO UPDATE. Idempotente.

**Use case.** Objeto que orquesta una operación de negocio. Un método `execute()`. Vive en `app/application/use_cases/`.

**WAL (Write-Ahead Logging).** Modo de journal de SQLite que permite lectura concurrente durante escritura. Activado por `PRAGMA journal_mode = WAL`.

---

## Convenciones del proyecto

- **RF-NN** — Requisito funcional numerado.
- **RNF-NN** — Requisito no funcional numerado.
- **RN-NN** — Regla de negocio numerada.
- **R-NN** — Riesgo numerado.
- **P-NN** — Pregunta abierta numerada.
- **D-NN** — Decisión firme numerada.
- **SUP-NN** — Supuesto numerado.
- **ADR-NNNN** — Architecture Decision Record.
