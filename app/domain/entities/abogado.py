"""Entidad Abogado. Ver app/domain/CLAUDE.md.

Invariantes (RN-06):
  - `cedula` es la llave estable, no el nombre.
  - Si `cedula` o `nombres` vacíos, la entidad es inválida.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Abogado:
    """Abogado del catálogo interno. Ver docs/glossary.md."""

    cedula: str
    nombres: str
    tarjeta_profesional: str | None = None
    correo: str | None = None
    genero: str | None = None
    activo: bool = True

    def __post_init__(self) -> None:
        if not self.cedula:
            raise ValueError("Abogado.cedula no puede estar vacía (RN-06)")
        if not self.nombres:
            raise ValueError("Abogado.nombres no puede estar vacío")
