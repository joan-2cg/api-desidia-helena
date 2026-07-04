# ADR 0001 — Anti-Corruption Layer entre Helena y Desidia

## Estado
Aceptada — 2 jul 2026.

## Contexto

La estructura interna de Helena (SAP NetWeaver Portal) usa nombres posicionales
en su API JSON (`primero`, `segundo`, `tercero`, `cuarto`, `quinto`, `sexto`,
`fecha_demanda`). Esto se documenta en `Update_Helena_API.py` v3 líneas 240-270
del proyecto RPA legado.

Desidia por su lado usa nombres semánticos (`Numero_Proceso`, `Tipo_Proceso`,
`Solicitante`, etc.) con las inconsistencias históricas propias
(`NumeroProceso` vs `Numero_Proceso`).

Fabián Alexander Zapata en la reunión del 2 jul (17:27) estableció que la
lógica de transformación queda del lado del consumidor:

> "La deuda técnica quedaría más desde el lado de la lógica de Desidia, que
> tiene que antes de enviar un dato, estructurarlo conforme a tú lo tienes."

## Decisión

Se implementa un **Anti-Corruption Layer (ACL)** siguiendo el patrón DDD:

- Entidades del dominio (`app/domain/entities/`) son puras Python (dataclasses
  frozen), no saben nada de Helena.
- Puertos en `app/domain/ports/` definen contratos abstractos (`Protocol`).
- Adaptadores en `app/infrastructure/helena/` implementan esos puertos.
- Todo el mapping JSON crudo → entidad ocurre en un único archivo:
  `app/infrastructure/helena/schemas.py`.

## Consecuencias

**Positivas:**
- Cambios de contrato en Helena impactan solo el adapter.
- Domain y Application se pueden testear con `FakeHelenaGateway` sin necesidad de Helena real.
- Preparación natural para migración cuando Helena absorba a Desidia (RN-03).
- Facilita cambiar de HTTP a otro transport (gRPC, cola de mensajes) si es necesario.

**Negativas:**
- Una capa más de indirección; entidades duplicadas entre `domain/entities` y
  `persistence/models` y `interfaces/schemas`. Aceptable para el tamaño.
- Costo de mantener `FakeHelenaGateway` sincronizado con el real.

## Alternativas consideradas

1. **Consumo directo desde routers de FastAPI** — Rechazada. Acopla HTTP con transformación.
2. **Adapter en Desidia sin ACL formal** — Rechazada. Reproduce el mismo problema del `Update_Helena_API.py` actual: la lógica de transformación se mezcla con orquestación.
3. **Generar entidades desde OpenAPI de Helena** — Postergada. Requiere que Erik entregue una spec OpenAPI, que no está confirmado.

## Archivos afectados

- `app/domain/ports/helena_gateway.py`
- `app/infrastructure/helena/http_gateway.py`
- `app/infrastructure/helena/fake_gateway.py`
- `app/infrastructure/helena/schemas.py`
