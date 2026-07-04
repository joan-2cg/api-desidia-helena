# ADR 0005 — Solo sincronizar procesos "en gestión" en V1

## Estado

Aceptada — 3 jul 2026.

## Contexto

Helena mantiene tanto **procesos activos ("en gestión")** como **procesos finalizados**. La sincronización completa histórica de un abogado con ~100-500 procesos activos y potencialmente miles de finalizados sería excesivamente costosa (ancho de banda, tiempo de respuesta, escritura en SQLite).

En la reunión, Erik preguntó explícitamente por el corte (42:56 – 42:50):

> *"Solamente voy a retornar procesos asignados, procesos que estén gestionados por un abogado, cierto, o necesitamos otro tipo de procesos?"*

Miguel respondió (44:04):

> *"Pues a ver, de momento no, porque pues la el grupo principal de la es cuando el caso está en gestión."*

## Decisión

El servicio de sábana de Helena retorna **solamente procesos activos ("en gestión")**. Los finalizados quedan **fuera del alcance de V1**.

Definición operativa: proceso en gestión es aquel cuyo `estado` **no está en** el conjunto `{Finalizado, Archivado, Terminado}`.

Método `Proceso.esta_en_gestion()` en `app/domain/entities/proceso.py` codifica esta regla.

## Consecuencias

- **Positivas:** El universo de sincronización es manejable. Bootstrap de un abogado se completa en minutos, no horas. La BD local no se llena con procesos que no están en operación diaria.
- **Negativas:** Consultas históricas de procesos finalizados requieren volver a Helena (o mantenerlos en una tabla histórica que no se implementa en V1).
- **Compatibilidad futura:** V2 puede añadir un parámetro `incluir_finalizados=true` al endpoint de sábana sin romper compatibilidad. Los use cases están escritos para no asumir "todos los procesos", solo "los que Helena devuelva".

## Impacto en código

- `app/domain/entities/proceso.py::Proceso.esta_en_gestion` — regla codificada.
- `app/infrastructure/helena/fake_gateway.py` — `_seed()` genera solo procesos activos por defecto.
- `app/application/use_cases/sync_sabana.py` — no filtra localmente; confía en que Helena ya envió solo los activos.

## Cuándo revisar esta decisión

- Cuando un abogado pida ver un proceso finalizado en Desidia (ampliación de scope).
- Cuando se implemente reportería histórica.
- Cuando el volumen de procesos activos por abogado supere las decenas de miles (poco probable dado que hay ~27,500 en total y son 5 abogados).

## Referencias

- Regla de negocio RN-04 en `docs/reference/Analisis_Funcional_Tecnico_API_Desidia_Helena.docx` §6.
- Requisito RF-07 en el análisis funcional §4.
- Reunión 42:50 – 44:04.
