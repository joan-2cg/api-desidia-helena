"""rename abogados a abogados_helena

SQLite compara nombres de tabla sin distinguir mayúsculas/minúsculas: la
tabla `abogados` del schema reestructurado colisiona con la tabla legada
`Abogados` de Desidia en el mismo gestion_juridica.db (D-12). Se renombra
la tabla propia de esta API para no tocar nada del schema legado (RN-01).
Ver hallazgo 2026-07-08 en docs/diario.md.

SQLite ≥3.25 propaga el rename automáticamente a las cláusulas FK de
`procesos.cedula_abogado_activo` y `asignaciones.cedula_abogado`.

Revision ID: fbd3111472e9
Revises: a57a675a0c59
Create Date: 2026-07-08 01:24:14.879821
"""

from collections.abc import Sequence

from alembic import op

revision: str = "fbd3111472e9"
down_revision: str | None = "a57a675a0c59"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.rename_table("abogados", "abogados_helena")


def downgrade() -> None:
    op.rename_table("abogados_helena", "abogados")
