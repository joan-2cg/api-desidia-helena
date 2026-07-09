# Guía de contribución

> Cómo aportar código, docs o correcciones a este proyecto. Léela antes de tu
> primer cambio, se suba directo o pase por PR.

## Antes de empezar

1. Lee el [`README.md`](README.md) completo — qué hace la API y cómo está
   armada.
2. Sigue [`docs/runbook.md`](docs/runbook.md) para instalar y correr la API
   localmente — cada paso está verificado, debería funcionarte tal cual.
3. Revisa [`docs/architecture.md`](docs/architecture.md) — capas, dirección
   de dependencias entre ellas, y los patrones de diseño aplicados.
4. Revisa [`docs/glossary.md`](docs/glossary.md) si algún término del
   dominio jurídico o técnico no te es claro.


## Flujo de trabajo

> **Estado actual del proyecto:**
> Hoy todo el trabajo se hace directo sobre la rama compartida `feature`,
> con commits pequeños y descriptivos, sin abrir una rama nueva por cada
> cambio ni un PR por cada commit — el volumen y el plazo no lo justifican
> todavía. Lo que **sí** protege la calidad en este modo es que cada push
> a `feature` corre el mismo CI que correría un PR (`ruff`, `black`,
> `mypy --strict`, `pytest`) — nada se sube sin pasar esos checks.
>
> El modelo de abajo (rama por cambio + PR + revisión) es el objetivo para
> cuando el trabajo se reparta entre más de una persona, o cuando cambios
> grandes/riesgosos ameriten una revisión antes de integrarse. Úsalo desde
> ya si tu cambio es grande, riesgoso, o si hay más de una persona
> trabajando en paralelo.

### 1. Crear una rama desde `main` (para cambios grandes o en paralelo)

```powershell
git checkout main
git pull
git checkout -b <tipo>/<descripcion-corta-kebab-case>
```

Ejemplos:

- `feat/bootstrap-sse`
- `fix/keyring-null-check`
- `test/domain-asignaciones-property-based`
- `docs/actualizar-runbook`

Si estás en el modo actual (solo, plazo apretado), sigue directo en
`feature` y salta al paso 2.

### 2. Codifica en commits pequeños

Un commit = un cambio lógicamente atómico. Preferir varios commits chicos a
uno gigante. Usa `git add -p` para hacer staging selectivo cuando un mismo
archivo mezcla cambios de distinto tipo.

### 3. Mensajes de commit — Conventional Commits

Formato obligatorio:

```
<tipo>(<scope>): <descripción corta imperativa en español>

[cuerpo opcional explicando el porqué]
```

**Tipos permitidos:**

| Tipo | Cuándo usarlo |
|---|---|
| `feat` | Nueva funcionalidad de usuario |
| `fix` | Corrección de bug |
| `docs` | Cambios solo de documentación |
| `test` | Agregar o corregir tests |
| `refactor` | Cambio de código sin afectar comportamiento externo |
| `perf` | Mejora de rendimiento |
| `chore` | Tooling, build, dependencias, sin impacto de código |
| `style` | Formato — casi nunca hace falta manual, `pre-commit`/CI lo aplican |
| `build` | Cambios en el sistema de build o dependencias |
| `ci` | Cambios en GitHub Actions u otra integración continua |

**Scope** = paquete o módulo afectado, en minúsculas: `sabana`, `expediente`,
`helena`, `domain`, `persistence`, `auth`, `readme`, `runbook`, `alembic`,
`ci`, `deps`, `integrations`.

**Ejemplos correctos:**

```
feat(sabana): endpoint POST /sabana/bootstrap con streaming SSE
fix(persistence): renombrar tabla para evitar colisión con legado
docs(readme): actualizar guia de instalacion verificada
test(domain): property-based para reglas de asignacion con hypothesis
refactor(helena): extraer parsing de fecha a un helper puro
chore(deps): bump pydantic a 2.10
```

**Ejemplos incorrectos** (no pasan review):

```
❌ arreglos varios
❌ WIP
❌ Update main.py
❌ feat: cosas
```

### 4. Corre la calidad de código antes de comitear

Si instalaste los hooks (`pre-commit install`, una sola vez), `ruff` y
`ruff-format` corren automáticamente en cada commit. Para correr todo el
set de verificaciones manualmente (lo mismo que corre el CI en GitHub):

```powershell
ruff check app tests scripts --fix
black app tests scripts
mypy app
pytest -m "not real" --cov=app --cov-report=term-missing
```

Todo debe pasar en verde. Si `mypy` marca un error nuevo, arréglalo — nunca
`# type: ignore` sin una razón documentada al lado.

### 5. Push

**Modo actual (directo en `feature`):**

```powershell
git push origin feature
```

El CI corre automáticamente sobre ese push — revisa que quede en verde en
GitHub Actions antes de dar el trabajo por terminado.

**Modo con rama propia (cambio grande, riesgoso, o en paralelo con otra
persona):**

```powershell
git push -u origin <nombre-de-tu-rama>
```

Abre el PR hacia `main` (o hacia `feature`, la que sea la rama de
integración activa en ese momento). En la descripción incluye:

- **Qué cambia** — resumen en 2-3 frases.
- **Por qué** — el problema o requisito que resuelve.
- **Cómo probarlo** — pasos concretos para que el revisor lo valide.
- **Checklist** (ver abajo).

### 6. CI automático + revisión

Cada push a `main`/`feature`, y cada Pull Request hacia `main`, dispara
automáticamente el workflow de GitHub Actions (`.github/workflows/ci.yml`):
`ruff`, `black --check`, `mypy --strict` y `pytest`. **Nada se da por
terminado con el CI en rojo**, se haya abierto PR o no.

Cuando el cambio sí pasa por PR: **Miguel Villegas es el revisor humano por
defecto**. Es mentoría más que aprobación formal — espera comentarios y
cambios sugeridos en la primera pasada, es parte normal del proceso.

Reglas duras cuando hay PR abierto:

- **Nada de merge directo a `main`** sin pasar por PR.
- **Nada de self-merge** — espera aprobación explícita.
- **Squash merge preferido** — un PR se convierte en un commit limpio en
  `main`.

El merge final de `feature` hacia `main` (cerrando un ciclo de trabajo)
**siempre** pasa por PR y revisión, incluso si los commits individuales
dentro de `feature` no la tuvieron uno por uno.

## Checklist antes de dar un cambio por terminado (con o sin PR)

- [ ] `pytest -m "not real"` pasa en verde localmente.
- [ ] `ruff check app tests scripts` sin errores.
- [ ] `black --check app tests scripts` sin cambios pendientes.
- [ ] `mypy app` sin errores nuevos.
- [ ] La cobertura no bajó (`pytest --cov=app --cov-report=term-missing`).
- [ ] Docstrings en español (estilo Google) en las funciones/clases nuevas.
- [ ] Si el cambio toca la base de datos: migración Alembic generada con
      `alembic revision --autogenerate -m "descripcion"`, revisada a mano
      (el autogenerate no siempre acierta con SQLite).
- [ ] Si el cambio toca `main2.py`/`api_client.py` de Control Desidia
      (fuera de este repo): actualiza también la copia de referencia en
      `integrations/desidia_client/` y su `README.md`.
- [ ] Mensaje de commit sigue Conventional Commits.
- [ ] Si hay PR abierto, su descripción explica el "qué" y el "por qué", no solo el "qué".

## Reglas de arquitectura no negociables

1. **Dirección de dependencias** (detalle en `docs/architecture.md`):
   - `domain` no importa de ninguna otra capa de `app`.
   - `application` no importa de `infrastructure` ni de `interfaces`.
   - `infrastructure` no importa de `application` ni de `interfaces`.
   - Si `ruff`/`mypy` marcan una violación de este tipo, la solución nunca
     es silenciar el linter — es rediseñar dónde vive el código.

2. **Nunca:**
   - Guardar credenciales en `.env` versionado, en código, o en CSV.
   - Loguear PII (cédulas, correos, nombres) en texto claro — usar el
     processor de redacción de `app/shared/logging.py`.
   - `raise Exception(...)` genérico — usar las excepciones tipadas de
     `app/domain/exceptions.py`.
   - `raise HTTPException(...)` fuera de `app/interfaces/http/errors.py` —
     las excepciones del dominio se traducen ahí, en un solo lugar.
   - `# type: ignore` sin un comentario que explique por qué es necesario.
   - Comitear archivos `.db`, `.sqlite`, `logs/*.log`, o el `.venv/`.

3. **Siempre:**
   - Tests para código nuevo — dominio ≥80% de cobertura, aplicación ≥70%,
     global ≥50%.
   - Type hints estrictos (`mypy --strict` sin errores).
   - Fechas timezone-aware (`datetime` con `tzinfo`, nunca ingenuo).
   - Idempotencia en cualquier operación de sincronización o escritura
     masiva — correrla dos veces debe dar el mismo resultado.

## Cómo reportar un problema

Antes de abrir un issue en GitHub:

1. Verifica si ya hay un issue abierto para lo mismo.
2. Revisa [`docs/runbook.md`](docs/runbook.md) si parece un problema
   operativo (la API no arranca, un endpoint responde distinto a lo
   esperado, etc.).
3. Prepara un reproductor mínimo — el comando exacto que falla, no una
   descripción general.

En el issue incluye:

- Comando exacto ejecutado.
- Salida completa (incluyendo el traceback si lo hay).
- Versión de Python (`python --version`).
- Sistema operativo.
- Contenido de tu `.env` **sin credenciales** (solo las rutas/URLs
  configuradas).

---

*Guía actualizada para reflejar el estado del proyecto tras la primera
integración funcional con Helena y la activación de CI en GitHub Actions.*
