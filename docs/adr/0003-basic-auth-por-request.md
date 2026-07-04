# ADR 0003 — Basic Auth por request (no token) para consumir Helena

## Estado
Aceptada — 2 jul 2026 (con reserva: deuda técnica documentada).

## Contexto

En la reunión del 2 jul, Erik (33:17) y Fabián (39:19) discutieron la
autenticación. Erik propuso usar Basic Auth por request en lugar de un flujo
OAuth con token para reducir tiempo de implementación. Fabián preguntó
explícitamente el motivo:

> "¿Cuál es el problema de pronto de generar un token? Sí, o sea..."

Erik respondió (34:38):
> "No hay problema. De hecho, hoy en día lo tenemos. El tema realmente es
> para quitarnos ese tiempo de desarrollo."

Fabián aceptó con el argumento de escenario controlado (37:29):
> "Inicialmente son escenarios controlados los que nosotros vamos a hacer.
> O sea, es una aplicación que nosotros no estamos desplegando a producción
> por acceso web (…) sino hacer un ejecutable en cada computador."

## Decisión

Usar **Basic Auth por request** (usuario + contraseña en header
`Authorization: Basic base64(user:pass)` en cada llamada) contra los
servicios de Helena.

- Credenciales técnicas (no de usuario final).
- Almacenadas en keyring del SO (`Helena.API.Medellin`), nunca en `.env` ni código.
- Transportadas siempre sobre HTTPS.

## Consecuencias

**Positivas:**
- Elimina la implementación del flujo token (~4 horas de desarrollo).
- Simple de depurar. No requiere refresh de tokens.
- Reduce superficie de estados: no hay token expirado que manejar.

**Negativas / deuda técnica:**
- No cumple buenas prácticas de largo plazo (OAuth 2.0 es el estándar).
- Rotación de credenciales requiere despliegue coordinado.
- Cada request paga el costo de handshake de autenticación en el servidor.
- Si Helena implementa rate limiting o detección de brute-force, puede bloquear
  a la API por patrón de tráfico.

## Mitigaciones

- `HelenaHttpGateway` diseñado para intercambiar el esquema de auth sin cambiar
  otras capas. Migración futura a OAuth solo toca ese archivo.
- Documentar como deuda técnica prioritaria en `CLAUDE.md` §11.
- Escanear logs mensualmente para detectar patrones anómalos.

## Alternativas consideradas

1. **OAuth 2.0 client_credentials** — La correcta a largo plazo. Postergada por plazo.
2. **JWT emitido por Helena** — Similar a OAuth. Requiere que Helena implemente emisión.
3. **mTLS** — Descartada. Requiere gestión de certificados en cada equipo.

## Archivos afectados

- `app/infrastructure/helena/http_gateway.py` (header Basic)
- `app/interfaces/http/dependencies.py` (recupera creds de keyring)
- `scripts/setup_credentials.py` (setup inicial)
- `.env.example` (`KEYRING_SERVICE`)

## Revisión

Revisar este ADR en enero 2027 (6 meses después de entrega). Si el proyecto
sigue vigente, evaluar migración a OAuth.
