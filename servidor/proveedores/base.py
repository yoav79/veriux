"""Interfaz común de los proveedores de fotografías.

Cada proveedor declara su tipo:
  integrado -> devuelve resultados reales dentro de la aplicación.
  externo   -> solo prepara un enlace a un buscador externo (no se integra).
  manual    -> lo resuelve la persona (archivo, arrastre o portapapeles).

Para sumar un proveedor o un fabricante autorizado basta con heredar de
ImageSearchProvider y registrarlo en registro.py.
"""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field

LIMITES = {
    "integrado": 12,
    "externo": 12,
    "manual": 12,
}


@dataclass
class ResultadoImagen:
    id: str
    fuente: str
    titulo: str
    url_imagen: str
    url_original: str
    ancho: int = 0
    alto: int = 0
    licencia: str = ""
    licencia_url: str = ""
    autor: str = ""
    descripcion: str = ""
    motor: str = ""
    es_enlace: bool = False

    def como_dict(self) -> dict:
        return asdict(self)


class ImageSearchProvider(ABC):
    nombre: str = ""
    tipo: str = "integrado"
    descripcion: str = ""
    maximo: int = 12

    def disponible(self) -> bool:
        return True

    @abstractmethod
    async def buscar(self, consulta: str, limite: int = 12) -> list[ResultadoImagen]:
        """Devuelve resultados reales para la consulta."""

    async def enlace(self, consulta: str) -> str | None:
        """Enlace preparado a un buscador externo (solo para tipo='externo')."""
        return None

    def ficha(self) -> dict:
        return {
            "nombre": self.nombre,
            "tipo": self.tipo,
            "descripcion": self.descripcion,
            "disponible": self.disponible(),
            "maximo": min(self.maximo, LIMITES.get(self.tipo, 12)),
        }


class Semforo:
    """Regula la carga: máximo de búsquedas concurrentes y ritmo por proveedor."""

    def __init__(self, maximo: int = 3):
        self._semaforo = asyncio.Semaphore(maximo)
        self.maximo = maximo

    async def __aenter__(self):
        await self._semaforo.acquire()
        return self

    async def __aexit__(self, *_exc):
        self._semaforo.release()
