"""Proveedor integrado: Wikimedia Commons (API oficial, sin scraping)."""
from __future__ import annotations

import asyncio
import re
import time

import httpx

from .. import seguridad
from .base import ImageSearchProvider, ResultadoImagen

API = "https://commons.wikimedia.org/w/api.php"
SIN_TEXTO = re.compile(r"<[^>]+>")


def _texto(html: str) -> str:
    return SIN_TEXTO.sub("", html or "").strip()


class CommonsProveedor(ImageSearchProvider):
    nombre = "Wikimedia Commons"
    tipo = "integrado"
    descripcion = "API oficial de Wikimedia Commons (archivos libres con licencia)"
    maximo = 12

    def __init__(self, intervalo: float = 1.2, intentos: int = 3):
        self._candado = asyncio.Lock()
        self._ultimo = 0.0
        self.intervalo = intervalo
        self.intentos = intentos

    async def _api(self, params: dict) -> dict:
        cabeceras = {"User-Agent": seguridad.AGENTE}
        async with self._candado:
            espera = self.intervalo - (time.monotonic() - self._ultimo)
            if espera > 0:
                await asyncio.sleep(espera)
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=8)) as cliente:
                    respuesta = await cliente.get(API, params=params, headers=cabeceras)
            finally:
                self._ultimo = time.monotonic()
        datos = respuesta.json()
        if "error" in datos:
            codigo = datos["error"].get("code", "desconocido")
            if codigo == "cirrussearch-too-busy-error":
                raise RuntimeError("El buscador está ocupado en este momento. Reintenta.")
            raise RuntimeError(f"El buscador respondió con error: {codigo}")
        return datos

    async def buscar(self, consulta: str, limite: int = 12) -> list[ResultadoImagen]:
        limite = max(1, min(limite, self.maximo))
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrlimit": str(limite),
            "gsrsearch": consulta,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
        }
        ultimo_error = None
        for intento in range(self.intentos):
            try:
                datos = await self._api(params)
                break
            except (RuntimeError, httpx.HTTPError) as exc:
                ultimo_error = exc
                if intento + 1 < self.intentos:
                    await asyncio.sleep(1.5 * (intento + 1))
        else:
            raise ultimo_error  # type: ignore[misc]

        paginas = (datos.get("query") or {}).get("pages") or {}
        resultados = []
        for pagina in paginas.values():
            info = (pagina.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            if mime not in ("image/jpeg", "image/png", "image/webp"):
                continue
            ancho, alto = info.get("width", 0), info.get("height", 0)
            if max(ancho, alto) < 200:
                continue
            meta = info.get("extmetadata") or {}
            titulo = pagina.get("title", "")
            resultados.append(ResultadoImagen(
                id=str(pagina.get("pageid", titulo)),
                fuente=self.nombre,
                titulo=titulo.removeprefix("File:"),
                url_imagen=info.get("url", ""),
                url_original="https://commons.wikimedia.org/wiki/" +
                             titulo.replace(" ", "_"),
                ancho=ancho,
                alto=alto,
                licencia=_texto((meta.get("LicenseShortName") or {}).get("value", "")),
                licencia_url=_texto((meta.get("LicenseUrl") or {}).get("value", "")),
                autor=_texto((meta.get("Artist") or {}).get("value", "")),
                descripcion=_texto((meta.get("ImageDescription") or {}).get("value", ""))[:300],
                motor=self.nombre,
            ))
        return resultados[:limite]
