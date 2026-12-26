"""Proveedor manual: archivo, arrastre y soltar o portapapeles.

No busca nada por su cuenta; la persona entrega la fotografía. La aplicación
la valida con las mismas reglas que las descargadas.
"""
from __future__ import annotations

from .base import ImageSearchProvider


class ManualProveedor(ImageSearchProvider):
    nombre = "Carga manual"
    tipo = "manual"
    descripcion = "Archivo del equipo, arrastre y soltar o portapapeles"

    async def buscar(self, consulta: str, limite: int = 12) -> list:
        return []
