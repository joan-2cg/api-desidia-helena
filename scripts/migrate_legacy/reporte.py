"""Estructura de reporte compartida por todas las etapas de migración."""

from __future__ import annotations

from dataclasses import dataclass, field

MAX_WARNINGS_IMPRESOS = 10


@dataclass
class ReporteTabla:
    """Resumen de una etapa de migración. Se imprime al final."""

    nombre: str
    leidas: int = 0
    migradas: int = 0
    nuevas: int = 0
    actualizadas: int = 0
    omitidas: int = 0
    warnings: list[str] = field(default_factory=list)

    def imprimir(self) -> None:
        print(f"\n--- {self.nombre} ---")
        print(f"  Leídas:      {self.leidas}")
        detalle = f"nuevas={self.nuevas}, actualizadas={self.actualizadas}"
        print(f"  Migradas:    {self.migradas} ({detalle})")
        print(f"  Omitidas:    {self.omitidas}")
        for w in self.warnings[:MAX_WARNINGS_IMPRESOS]:
            print(f"  [!] {w}")
        restantes = len(self.warnings) - MAX_WARNINGS_IMPRESOS
        if restantes > 0:
            print(f"  [!] ... y {restantes} warnings más")
