"""Vinculación explícita entre la extensión de Chrome y el servicio local.

El token se genera aleatoriamente en cada arranque del servidor y se guarda
en el directorio de datos (fuera del repositorio). Vero lo copia de Veriux
(al pulsar el botón «Vincular extensión») y lo pega en la extensión.
Sin token válido, los endpoints /api/ext/* responden 403. Los demás
endpoints no cambian: Veriux funciona igual sin extensión.
Revocar = generar nuevo token (la extensión vieja deja de funcionar).
"""
from __future__ import annotations

import secrets

from . import biblioteca

ARCHIVO = "token_ext.txt"


def _ruta():
    return biblioteca.directorio_datos() / ARCHIVO


def generar() -> str:
    _ruta().parent.mkdir(parents=True, exist_ok=True)  # el directorio puede no existir aún
    token = secrets.token_urlsafe(24)
    _ruta().write_text(token, encoding="utf-8")
    return token


def obtener() -> str:
    ruta = _ruta()
    if not ruta.exists():
        return generar()
    return ruta.read_text(encoding="utf-8").strip()


def validar(token: str | None) -> bool:
    return bool(token) and secrets.compare_digest(token or "", obtener())


def revocar() -> str:
    return generar()
