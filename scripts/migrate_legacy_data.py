"""Traspasa datos de la BD legada a la BD reestructurada.

⚠️  PENDIENTE Día 2 (Sábado 4 jul 2026).
Ver docs/reference/Diseno_API_Integracion_Helena_Desidia.md §9.4 y
app/infrastructure/persistence/CLAUDE.md §"Migración de datos legacy".

Precondiciones:
  1. La BD nueva ya existe con schema aplicado (`alembic upgrade head`).
  2. Trabajar siempre sobre COPIA de C:\\RPA\\Inventario\\gestion_juridica.db,
     nunca sobre el original.
  3. Miguel revisa el script antes de correrlo sobre datos reales.

Pasos:
  1. Abrir BD vieja (readonly).
  2. Leer Helena + Data_Proceso + Apoderados + Expediente_Helena.
  3. Deduplicar. Normalizar fechas (TEXT → datetime UTC).
  4. UPSERT masivo en las tablas nuevas por chunks de 500.
  5. Reportar filas migradas por tabla + warnings de inconsistencias
     (ej. nombres de abogado sin match a catálogo, procesos con múltiples
     asignaciones activas).
"""
from __future__ import annotations

# TODO(Día 2): implementar. Ver docstring para el plan.
raise NotImplementedError("Pendiente Día 2. Ver docstring y el diseño §9.4.")
