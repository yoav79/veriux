"""Registro de proveedores de fotografías.

Para incorporar un proveedor o un fabricante autorizado:
  1. Crear un módulo que herede de ImageSearchProvider.
  2. Importarlo y registrarlo aquí con registrar().
"""
from __future__ import annotations

from .base import ImageSearchProvider, ResultadoImagen, Semforo
from .commons import CommonsProveedor
from .externos import BingImagenesProveedor, GoogleImagenesProveedor
from .manual import ManualProveedor

__all__ = [
    "ImageSearchProvider", "ResultadoImagen", "Semforo",
    "CommonsProveedor", "GoogleImagenesProveedor", "BingImagenesProveedor",
    "ManualProveedor", "registrar", "proveedores", "integrados", "externos",
    "manual", "SemaforoGlobal",
]

_LISTA: list[ImageSearchProvider] = []
SemaforoGlobal = Semforo(3)


def registrar(proveedor: ImageSearchProvider) -> None:
    _LISTA.append(proveedor)


def proveedores() -> list[ImageSearchProvider]:
    return list(_LISTA)


def integrados() -> list[ImageSearchProvider]:
    return [p for p in _LISTA if p.tipo == "integrado"]


def externos() -> list[ImageSearchProvider]:
    return [p for p in _LISTA if p.tipo == "externo"]


def manual() -> ImageSearchProvider | None:
    return next((p for p in _LISTA if p.tipo == "manual"), None)


registrar(CommonsProveedor())
registrar(GoogleImagenesProveedor())
registrar(BingImagenesProveedor())
registrar(ManualProveedor())
