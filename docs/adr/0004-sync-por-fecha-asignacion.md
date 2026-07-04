# ADR 0004 — Sincronización incremental por `fecha_asignacion`

## Estado

Aceptada — 3 jul 2026.

## Contexto

La reunión definió que el sync no debe sobreescribir constantemente toda la información (Erik, 44:24). Existen dos candidatos como cursor de sincronización incremental:

1. **`fecha_registro`** — fecha en que Helena registró el proceso por primera vez.
2. **`fecha_asignacion`** — fecha en que un abogado quedó asignado al proceso.

Un proceso puede cambiar de abogado en el tiempo (RN-05: "hoy Lady, mañana Fabián porque Lady se fue de vacaciones"). Si usáramos `fecha_registro`, los cambios de asignación posteriores no dispararían sync — y nos quedaríamos con abogados obsoletos.

## Decisión

El cursor de sincronización incremental es **`fecha_asignacion`**. El servicio de sábana de Helena recibe un rango sobre este campo. Miguel propuso esta lectura en la reunión (44:29) y Erik la aceptó.

Cada sync guarda su timestamp exitoso por cédula en la tabla `sync_jobs`. La próxima corrida usa ese timestamp como `fecha_desde` (delta incremental).

## Consecuencias

- **Positivas:** capturamos cambios de asignación en tiempo real. La sincronización es proporcional al volumen de cambios, no al histórico completo. Coincide con la regla de negocio RN-07.
- **Negativas:** requiere que Helena exponga `fecha_asignacion` en la respuesta del segundo servicio (pendiente confirmar en el contrato de Erik).
- **Impacto en código:** `app/domain/entities/asignacion.py` tiene `fecha_asignacion` obligatorio. El use case `SyncSabana.execute` recibe `fecha_desde`/`fecha_hasta` opcionales. El repositorio de `SyncJob` mantiene el cursor.

## Referencias

- RN-05, RN-07 en `docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx` §6.
- RF-06, RF-08, RF-09 en el análisis funcional §4.
- Reunión 43:49 – 45:07 (transcripción).
