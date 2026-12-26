"""Seguridad del servicio local de búsqueda.

Reglas:
- Solo destinos públicos (http/https, puertos 80/443) y direcciones IP globales.
- Se bloquean redes privadas, loopback, link-local y servicios locales (SSRF).
- Las redirecciones se validan una por una.
- Límites de tiempo y de tamaño en toda descarga.
- El contenido se valida por firma real (magic bytes) y con Pillow.
"""
from __future__ import annotations

import asyncio
import io
import ipaddress
import os
import socket
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx
from PIL import Image

LIMITE_BYTES = int(os.environ.get("VERIUX_LIMITE_BYTES", 10 * 1024 * 1024))
DIMENSION_MAX = int(os.environ.get("VERIUX_DIMENSION_MAX", 6000))
UMBRAL_BAJA = int(os.environ.get("VERIUX_UMBRAL_BAJA", 600))
FORMATOS = {"JPEG", "PNG", "WEBP"}
MIME_POR_FORMATO = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
TIEMPO_DESCARGA = float(os.environ.get("VERIUX_TIEMPO_DESCARGA", 20))
# Wikimedia exige un agente identificable con contacto (política de UA).
AGENTE = os.environ.get("VERIUX_AGENTE", "ReyesStudio/0.2 (https://github.com/yoav79/veriux; yrios@ihct.mx)")

FIRMAS = (
    (b"\x89PNG\r\n\x1a\n", "PNG"),
    (b"\xff\xd8\xff", "JPEG"),
)


class DestinoInseguro(Exception):
    """La URL apunta a un destino no permitido."""


class ContenidoInvalido(Exception):
    """El archivo no es una imagen válida del tipo permitido."""


@dataclass
class ImagenValidada:
    formato: str
    ancho: int
    alto: int
    bytes: int
    advertencias: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return {
            "formato": self.formato,
            "ancho": self.ancho,
            "alto": self.alto,
            "bytes": self.bytes,
            "advertencias": self.advertencias,
        }


# --------------------------------------------------------------------- URLs
def _resolucion(host: str) -> list[ipaddress._BaseAddress]:
    try:
        info = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise DestinoInseguro(f"No se pudo resolver el dominio: {host}") from exc
    direcciones = []
    for item in info:
        try:
            direcciones.append(ipaddress.ip_address(item[4][0]))
        except ValueError:
            continue
    if not direcciones:
        raise DestinoInseguro(f"El dominio no resolvió direcciones IP: {host}")
    return direcciones


def es_destino_publico(url: str) -> list[str]:
    """Valida la URL y devuelve las direcciones IP globales a las que apunta."""
    partes = urlparse(url)
    if partes.scheme not in ("http", "https"):
        raise DestinoInseguro("Solo se permiten enlaces http o https.")
    if partes.username or partes.password:
        raise DestinoInseguro("Los enlaces con usuario y contraseña están bloqueados.")
    host = (partes.hostname or "").lower()
    if not host:
        raise DestinoInseguro("El enlace no tiene dominio.")
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        raise DestinoInseguro("Los servicios locales están bloqueados.")
    puerto = partes.port or (443 if partes.scheme == "https" else 80)
    if puerto not in (80, 443):
        raise DestinoInseguro(f"El puerto {puerto} no está permitido.")
    direcciones = _resolucion(host)
    for direccion in direcciones:
        if not direccion.is_global:
            raise DestinoInseguro(
                f"El dominio apunta a una red no pública ({direccion}).")
    return [str(d) for d in direcciones]


async def descargar(url: str, max_bytes: int = LIMITE_BYTES) -> tuple[bytes, str, str]:
    """Descarga una URL pública validando cada redirección. Devuelve (datos, mime, url_final)."""
    actual = url
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(TIEMPO_DESCARGA, connect=8.0),
        follow_redirects=False,
        headers={"User-Agent": AGENTE},
        verify=True,
    ) as cliente:
        for _ in range(4):
            await asyncio.to_thread(es_destino_publico, actual)
            async with cliente.stream("GET", actual) as respuesta:
                if respuesta.status_code in (301, 302, 303, 307, 308):
                    destino = respuesta.headers.get("location")
                    if not destino:
                        raise DestinoInseguro("Redirección sin destino.")
                    actual = str(respuesta.url.join(destino))
                    continue
                if respuesta.status_code != 200:
                    raise DestinoInseguro(
                        f"El servidor de la imagen respondió {respuesta.status_code}.")
                tipo = (respuesta.headers.get("content-type") or "").split(";")[0].strip()
                if tipo and tipo not in ("image/jpeg", "image/png", "image/webp",
                                         "image/jpg", "application/octet-stream"):
                    raise ContenidoInvalido(f"Tipo de contenido no permitido: {tipo}.")
                partes, total = [], 0
                async for trozo in respuesta.aiter_bytes():
                    total += len(trozo)
                    if total > max_bytes:
                        raise ContenidoInvalido(
                            f"La imagen supera el máximo de {max_bytes // 1024} KB.")
                    partes.append(trozo)
                return b"".join(partes), tipo, actual
    raise DestinoInseguro("Demasiadas redirecciones.")


# ---------------------------------------------------------------- imágenes
def validar_imagen(datos: bytes) -> ImagenValidada:
    """Valida el contenido real del archivo (firma + decodificación)."""
    if not datos:
        raise ContenidoInvalido("El archivo está vacío.")
    if len(datos) > LIMITE_BYTES:
        raise ContenidoInvalido(
            f"El archivo supera el máximo de {LIMITE_BYTES // 1024} KB.")
    formato = None
    for firma, nombre in FIRMAS:
        if datos.startswith(firma):
            formato = nombre
            break
    if formato is None and datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        formato = "WEBP"
    if formato is None:
        raise ContenidoInvalido("El archivo no es JPG, PNG ni WEBP.")
    Image.MAX_IMAGE_PIXELS = 60_000_000
    try:
        with Image.open(io.BytesIO(datos)) as imagen:
            imagen.verify()
        with Image.open(io.BytesIO(datos)) as imagen:
            ancho, alto = imagen.size
    except Exception as exc:
        raise ContenidoInvalido(f"El archivo no se pudo decodificar: {exc}") from exc
    advertencias = []
    if ancho > DIMENSION_MAX or alto > DIMENSION_MAX:
        raise ContenidoInvalido(
            f"Las dimensiones {ancho}×{alto} superan el máximo permitido "
            f"({DIMENSION_MAX} px).")
    if max(ancho, alto) < UMBRAL_BAJA:
        advertencias.append(
            f"Baja resolución ({ancho}×{alto}); se recomienda al menos {UMBRAL_BAJA} px.")
    return ImagenValidada(formato, ancho, alto, len(datos), advertencias)


