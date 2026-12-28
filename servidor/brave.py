"""Búsqueda opcional. El navegador nunca recibe la credencial."""
import asyncio
import os
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from .biblioteca import directorio_datos

router = APIRouter()
turno = asyncio.Lock()
siguiente = 0.0
URL = "https://api.search.brave.com/res/v1/images/search"


def clave():
    if os.getenv("BRAVE_API_KEY"):
        return os.environ["BRAVE_API_KEY"].strip()
    try:
        return (directorio_datos() / "brave.key").read_text("ascii").strip()
    except (OSError, UnicodeError):
        return ""


def error(texto, codigo=503):
    return JSONResponse({"error": texto}, status_code=codigo)


async def consultar(q, token):
    params = dict(q=q, country="MX", search_lang="es", count=12,
                  safesearch="strict", spellcheck="false")
    async with httpx.AsyncClient(timeout=14, follow_redirects=False) as cliente:
        return await cliente.get(URL, params=params, headers={
            "X-Subscription-Token": token, "Accept": "application/json"})


@router.post("/api/brave/buscar")
async def buscar(request: Request):
    global siguiente
    if request.headers.get("x-veriux") != "fotos":
        return error("Abre Veriux en esta computadora.", 403)
    token = clave()
    if not token:
        return {"error": "Configura Brave con configurar_brave.py o sube tu foto."}
    try:
        q = (await request.json()).get("q", "").strip()
    except (AttributeError, ValueError):
        q = ""
    if not 1 <= len(q) <= 250:
        return error("Escribe entre 1 y 250 caracteres.", 400)
    try:
        async with turno:
            await asyncio.sleep(max(0, siguiente - time.monotonic()))
            siguiente = time.monotonic() + 1.15
            r = await consultar(q, token)
        if r.status_code in (400, 401, 403, 422):
            return error("Revisa la consulta, la clave y el acceso a Brave Images.", 403)
        if r.status_code == 429:
            return error("Límite de Brave alcanzado. Intenta más tarde.", 429)
        r.raise_for_status()
        fotos = []
        for x in r.json()["results"][:12]:
            thumb = (x.get("thumbnail") or {}).get("src", "")
            if not thumb.startswith("https://") or not (urlsplit(thumb).hostname or "").endswith(".brave.com"):
                continue
            original = (x.get("properties") or {}).get("url") or ""
            fuente = x.get("url") or ""
            fotos.append(dict(thumb=thumb, original=original if original.startswith("https://") else "",
                              fuente=fuente if fuente.startswith(("https://", "http://")) else ""))
        return {"fotos": fotos}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        return error("Brave no respondió. Puedes subir tu foto o reintentar.")
