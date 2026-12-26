"""Proveedores externos: solo preparan un enlace a un buscador de imágenes.

No se raspa, no se integre y no se inventan resultados: el enlace se abre en
el navegador de la persona y ella elige la fotografía.
"""
from __future__ import annotations

from urllib.parse import quote_plus

from .base import ImageSearchProvider


class GoogleImagenesProveedor(ImageSearchProvider):
    nombre = "Google Imágenes"
    tipo = "externo"
    descripcion = "Consulta preparada; los resultados se ven en el navegador de Google"

    def disponible(self) -> bool:
        return True

    async def buscar(self, consulta: str, limite: int = 12) -> list:
        return []

    async def enlace(self, consulta: str) -> str:
        return ("https://www.google.com/search?udm=2&q=" + quote_plus(consulta))


class BingImagenesProveedor(ImageSearchProvider):
    nombre = "Bing Imágenes"
    tipo = "externo"
    descripcion = "Consulta preparada; los resultados se ven en el navegador de Bing"

    def disponible(self) -> bool:
        return True

    async def buscar(self, consulta: str, limite: int = 12) -> list:
        return []

    async def enlace(self, consulta: str) -> str:
        return "https://www.bing.com/images/search?q=" + quote_plus(consulta)
