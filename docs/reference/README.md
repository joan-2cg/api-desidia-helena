# Documentos de referencia

Esta carpeta contiene los documentos fuente del proyecto. Son la **verdad autoritativa** en su tema respectivo. Si algún archivo del código o de `docs/` contradice a estos, gana el documento de referencia.

## Contenido

### `Analisis_Funcional_Tecnico_API_Desidia_Helena.docx`

Análisis funcional y técnico oficial del proyecto en formato Word. Estructura:

1. Objetivo de la API.
2. Alcance del proyecto.
3. Funciones principales.
4. Requisitos funcionales (RF-01 a RF-12) con prioridad.
5. Requisitos no funcionales (RNF-01 a RNF-11) con categoría y prioridad.
6. Reglas de negocio (RN-01 a RN-10).
7. Integraciones y sistemas involucrados.
8. Actores y responsabilidades (8 actores identificados).
9. Flujos generales de funcionamiento (3 flujos).
10. Riesgos, supuestos y puntos pendientes.
11. Recomendaciones técnicas para la arquitectura.

Cada afirmación del documento está sustentada con cita textual de la transcripción de la reunión del 2 de julio de 2026 o con referencia al diccionario de datos. Marcadas como:

- **[DIRECTA]** — tomada literal de la reunión o documento.
- **[INFERIDA]** — deducida con lógica de contexto.
- **[PENDIENTE]** — requiere confirmación.

**Uso recomendado:** documento para compartir con Rey, Leidy, Miguel, Erik y equipos externos. Es el que se adjunta al ticket Aranda.

### `Diseno_API_Integracion_Helena_Desidia.md`

Diseño técnico detallado en Markdown. Contiene:

1. Contratos exactos de los tres endpoints (`/expediente/{np}`, `/sabana/sync`, `/sabana/bootstrap`).
2. Contrato esperado de los endpoints de Erik con adapter para campos posicionales.
3. Nuevo schema SQLAlchemy con FKs reales.
4. Mapping viejo → nuevo, tabla por tabla.
5. Autenticación y seguridad detalladas.
6. Errores tipados + mapeo HTTP.
7. Observabilidad y logs.
8. Estrategia de tests (pirámide).
9. Roadmap día por día del 2 al 8 de julio.
10. Riesgos con probabilidad, impacto y mitigación.
11. Preguntas abiertas para Miguel y Erik.
12. Checklist de definición de terminado (DoD) por endpoint.

**Uso recomendado:** documento para el desarrollador (tú). Es la "biblia" mientras se codifica.

### `Informe_Tecnico_Proyecto_API_Desidia_Helena.docx`

Informe técnico ejecutivo previo a la reunión formal del 2 de julio. Cubre:

- Situación actual: qué es Control Desidia, cómo funciona hoy con Playwright, cuál es el problema.
- Decisiones y directrices tomadas durante la primera fase.
- Análisis del origen de datos por tabla (Helena, SAMAI, interna).
- Problemas estructurales detectados en la BD vieja.
- Datos sensibles identificados (Ley 1581).
- Alcance completo del proyecto y responsabilidades por actor.
- Preguntas abiertas y decisiones pendientes.
- Resumen ejecutivo del proyecto en dos fases.

**Uso recomendado:** contexto ejecutivo para audiencias no técnicas (Rey, Leidy, o alguien nuevo que se sume al proyecto). Complementa el `Analisis_Funcional_Tecnico` con perspectiva de negocio y situación pre-reunión.

### `Diccionario_Datos_Control_Desidia.xlsx`

Diccionario de datos completo de la BD actual de Desidia (`gestion_juridica.db`). 10 hojas de Excel:

| Hoja | Contenido |
|---|---|
| Resumen | Motor, tablas totales, registros totales, tamaño |
| Motor_Ubicacion | Ruta, page size, WAL, integridad |
| Tablas | 14 tablas con PK, columnas, índices |
| Columnas | 113 columnas con tipo, NULL, PK, índice, sensibilidad |
| Indices | 12 índices declarados |
| Vistas | 10 vistas SQL con su definición |
| SQL_Objetos | DDL completo de tablas, vistas, índices |
| Campos_Compartidos | Campos repetidos entre tablas (por convención, sin FK) |
| Calidad_Datos | Completitud por columna (% con dato) |
| Datos_Sensibles | Campos con sensibilidad Media/Alta según Ley 1581 |

**Uso recomendado:** consulta antes de tocar el schema, antes de discutir con Miguel qué campo existe, y para el script de migración de datos legacy.

## Cómo se relacionan los cuatro documentos

```
                              ┌─────────────────────────┐
                              │ Informe_Tecnico (docx)  │
                              │ Contexto de negocio     │
                              │ Público: no técnico     │
                              └─────────┬───────────────┘
                                        │ (contexto previo)
                                        ▼
                              ┌─────────────────────────┐
                              │ Analisis_Funcional (docx)│
                              │ RF/RNF/RN oficiales      │
                              │ Público: mixto           │
                              └─────────┬───────────────┘
                                        │ (formaliza los requisitos)
                                        ▼
                              ┌─────────────────────────┐
                              │ Diseno_API (md)          │
                              │ Contratos, schema, code  │
                              │ Público: desarrollador   │
                              └─────────┬───────────────┘
                                        │ (dice qué construir)
                                        ▼
                              ┌─────────────────────────┐
                              │ Código en app/           │
                              │ Implementación           │
                              └─────────────────────────┘

                        Diccionario_Datos_Control_Desidia.xlsx
                        (consulta transversal cuando toca la BD)
```

## Convención de actualización

Estos documentos no se editan directamente en el proyecto. Cuando cambia algo funcional que impacta el análisis o el diseño:

1. Se edita el documento original (Word o Markdown según corresponda).
2. Se sube versión nueva a `docs/reference/`.
3. Se registra la versión en el header del documento.
4. Se anota en `docs/diario.md` la actualización.

**Nunca** hacer cambios pequeños de forma inconsistente entre el código y el documento de referencia. Si el documento se queda obsoleto, es un bug de proceso.
