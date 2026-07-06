# Guía de contribución

> Cómo aportar código, docs o correcciones a este proyecto. Léalo antes de tu primer PR.

## Antes de empezar

1. Leer el `README.md` completo — decisiones firmes, roadmap y estructura del proyecto.
2. Revisar `docs/architecture.md` — capas, dependencias entre ellas y patrones aplicados.
3. Revisar `docs/glossary.md` si algún término del dominio jurídico no es claro.
4. Si el cambio impacta una decisión ya tomada, revisar `docs/adr/` antes de proponer algo distinto.

## Flujo de trabajo

### 1. Crear branch desde `main`

```powershell
git checkout main
git pull
git checkout -b <tipo>/<descripcion-corta-kebab-case>
```

Ejemplos:

- `feat/sabana-endpoint-sync`
- `fix/keyring-null-check`
- `docs/adr-oauth2-migration`
- `test/domain-asignaciones-property-based`

### 2. Codificar en pequeños commits

Un commit = un cambio lógicamente atómico. Preferir muchos commits pequeños a uno gigante.

Usa `git add -p` para commits selectivos (staging por parcela, no por archivo entero).

### 3. Mensajes de commit — Conventional Commits

Formato obligatorio:

```
<tipo>(<scope>): <descripción corta imperativa en español>

[cuerpo opcional explicando el porqué]

[footer opcional con referencias a issues, ADRs]
```

**Tipos permitidos:**

| Tipo | Cuándo usarlo |
|---|---|
| `feat` | Nueva funcionalidad de usuario |
| `fix` | Corrección de bug |
| `docs` | Cambios sólo de documentación |
| `test` | Agregar o corregir tests |
| `refactor` | Cambio de código sin afectar comportamiento externo |
| `perf` | Mejora de performance |
| `chore` | Cambios de tooling, build, deps sin impacto de código |
| `style` | Formato (black, ruff) — casi nunca; los hooks los aplican |
| `build` | Cambios en build system o dependencias |
| `ci` | Cambios en CI/CD |
| `revert` | Reverter un commit |

**Scope** = paquete/módulo afectado en minúsculas: `sabana`, `expediente`, `helena`, `domain`, `docs`, `adr`, `alembic`, `deps`.

**Ejemplos correctos:**

```
feat(sabana): endpoint POST /sabana/sync con validación de cédula
fix(auth): manejar keyring vacío sin excepción
docs(adr): registrar decisión de migrar a OAuth2 en V2
test(domain): property-based para reglas de asignación con hypothesis
refactor(helena): extraer parsing de fecha a helper puro
chore(deps): bump pydantic a 2.10
```

**Ejemplos incorrectos** (rechazados en review):

```
❌ arreglos varios
❌ WIP
❌ Update main.py
❌ feat: cosas
❌ FEAT(SABANA): endpoint (mayúsculas)
```

### 4. Corre calidad de código antes de commitear

Los `pre-commit` hooks los corren automáticamente si están instalados (`pre-commit install`). Si no, hazlo manual:

```powershell
ruff check app tests --fix
black app tests
mypy app
pytest -q
```

Todo debe pasar en verde. Si `mypy` marca un error nuevo, arréglalo — no `# type: ignore` a lo loco.

### 5. Push y Pull Request

```powershell
git push -u origin <nombre-branch>
```

Abre el PR en GitHub. En la descripción incluye:

- **Qué cambia** — resumen ejecutivo en 2-3 frases.
- **Por qué** — el problema o requisito que resuelve. Referencia al RF, RNF o RN si aplica.
- **Cómo probarlo** — pasos concretos para que Miguel valide.
- **Screenshots** si hay cambios visibles (Swagger UI, etc.).
- **Checklist** (ver abajo).

### 6. Espera review

**Miguel Villegas es el revisor por defecto.** Es mentoría más que aprobación — sus feedbacks son bienvenidos como aprendizaje. Espera cambios sugeridos en primera pasada; es normal.

Reglas duras:

- **No merge directo a `main`.** Todo por PR.
- **No self-merge.** Espera aprobación explícita de Miguel.
- **Squash merge preferido.** Un PR = un commit en `main`.

## Checklist antes de abrir PR

Marcar todos:

- [ ] `pytest` pasa en verde.
- [ ] `ruff check app tests` sin errores.
- [ ] `mypy app` sin errores nuevos.
- [ ] Cobertura no baja (`pytest --cov=app`).
- [ ] Docstrings en las funciones/clases nuevas.
- [ ] Si toca arquitectura: nuevo ADR en `docs/adr/NNNN-titulo.md`.
- [ ] Si toca la BD: migración Alembic generada con `alembic revision --autogenerate`.
- [ ] `docs/diario.md` actualizado si el cambio es significativo.
- [ ] Mensaje de commit sigue Conventional Commits.
- [ ] PR describe el "qué" y el "por qué".

## Reglas de arquitectura no negociables

1. **Direcciones de dependencia** (ver `docs/architecture.md`):
   - `domain` no importa de nadie.
   - `application` no importa de `infrastructure` ni `interfaces`.
   - `infrastructure` no importa de `application` ni `interfaces`.

2. **Nunca**:
   - Guardar credenciales en `.env` versionado, código o CSV.
   - Loguear PII (cédulas, correos, nombres) en texto claro.
   - `raise Exception(...)` — usar excepciones tipadas del dominio.
   - `raise HTTPException(...)` fuera de `interfaces/http/errors.py`.
   - `# type: ignore` sin comentario explicativo del porqué.
   - Modificar `main2.py` de Desidia (hasta el Día 5 del roadmap).
   - Comitear archivos `.db`, `.sqlite`, `logs/*.log`, `.venv/`.

3. **Siempre**:
   - Tests para código nuevo.
   - Docstrings en español.
   - Type hints estrictos (`mypy --strict`).
   - Fechas timezone-aware (`datetime` con `tzinfo`).

## Cómo crear un ADR

Un Architecture Decision Record documenta una decisión arquitectónica y por qué. Ver `docs/adr/` para ejemplos.

```powershell
# Contar existentes
ls docs/adr/*.md | measure -Line

# Crear el siguiente (ejemplo: si existen hasta 0002, el próximo es 0003)
copy docs/adr/0001-anti-corruption-layer.md docs/adr/0003-titulo-kebab-case.md
```

Estructura mínima:

- **Estado** — Propuesta / Aceptada / Rechazada / Deprecada.
- **Contexto** — problema y restricciones.
- **Decisión** — qué se decidió.
- **Consecuencias** — trade-offs, impacto en código.

## Cómo actualizar la documentación

Cualquier archivo `.md` que quede desactualizado es un bug. Reglas:

- Cambios de arquitectura → actualizar `docs/architecture.md` **en el mismo PR** que el código.
- Nuevos términos del dominio → agregar a `docs/glossary.md`.
- Decisiones grandes → ADR nuevo.
- Estado del proyecto → `docs/diario.md`.

## Cómo reportar un problema

Antes de abrir un issue:

1. Buscar issues existentes por si ya está reportado.
2. Verificar contra `docs/runbook.md` si es problema operativo.
3. Preparar un reproductor mínimo.

En el issue incluir:

- Comando exacto ejecutado.
- Output completo (stack trace si hay).
- Versión de Python (`py -3.13 --version`).
- Sistema operativo.
- Contenido de `.env` (sin credenciales).

## Preguntas

Antes de preguntar a Miguel o al equipo Helena:

1. Buscar en `docs/reference/`.
2. Buscar en `docs/adr/` — puede haber una decisión previa.
3. Buscar en el `docs/diario.md`.
4. Buscar en el glosario.

Si aún no está claro, preguntar por Teams. Registrar la pregunta como issue en GitHub (etiqueta `pregunta`) o como comentario en el PR relacionado, para que quede rastreable para todo el equipo.

---

*Guía versión 1.0 · 3 jul 2026*
