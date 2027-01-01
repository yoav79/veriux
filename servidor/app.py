"""Servicio local de búsqueda de fotografías (solo 127.0.0.1).

Sirve la interfaz existente desde el mismo origen (http://127.0.0.1:PUERTO/)
y expone la API de búsqueda. No se abre a la red local, no usa CORS global y
valida el origen y el host de cada petición.
"""
from __future__ import annotations

import asyncio
import io
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from PIL import Image

from . import consulta as consultas
from .proveedores import registro
from . import seguridad
from . import biblioteca
from . import ext
from . import lote
from . import brave
from . import entrega
from .publicaciones import router as archivo_publicaciones
from . import catalogo
import json
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError
from . import familias

RAIZ = Path(__file__).resolve().parent.parent
app = FastAPI(title="Reyes Studio · servicio local", docs_url=None, redoc_url=None)

app.include_router(archivo_publicaciones)


@app.get("/publicaciones.js")
def archivo_js():
    return FileResponse(RAIZ / "publicaciones.js", media_type="application/javascript")


CACHE_RESULTADOS: dict[str, tuple[float, list[dict]]] = {}
CACHE_IMAGENES: dict[str, tuple[float, bytes, str, int, int]] = {}
CADUCIDAD = 600  # 10 minutos


# ------------------------------------------------------------- middleware
@app.middleware("http")
async def origen_y_host(request: Request, call_next):
    host = (request.headers.get("host") or "").lower()
    base = host.split(":")[0]
    if base not in ("127.0.0.1", "localhost"):
        return PlainTextResponse("Host no permitido.", status_code=403)
    origen = request.headers.get("origin")
    if origen:
        esquema = origen.split("://")[0].lower()
        base_origen = origen.split("://")[-1].split(":")[0].lower()
        # chrome-extension:// es un origen del navegador en ESTA máquina, pero
        # solo para las rutas de integración de la extensión (/api/ext/*,
        # /api/imagen y /api/estado). Las demás rutas de Veriux no son
        # accesibles desde una extensión: se rejectan por completo.
        if esquema == "chrome-extension":
            if not request.url.path.startswith(("/api/ext/", "/api/imagen",
                                                 "/api/estado")):
                return PlainTextResponse("Origen no permitido.", status_code=403)
        elif base_origen not in ("127.0.0.1", "localhost"):
            return PlainTextResponse("Origen no permitido.", status_code=403)
    return await call_next(request)


# ----------------------------------------------------------------- cache
def _cache_obtener(almacen: dict, clave: str):
    dato = almacen.get(clave)
    if dato and dato[0] > time.time():
        return dato[1]
    return None


def _cache_guardar(almacen: dict, clave: str, valor) -> None:
    almacen[clave] = (time.time() + CADUCIDAD, valor)
    if len(almacen) > 200:
        for viejo in list(almacen)[:100]:
            almacen.pop(viejo, None)


# ------------------------------------------------------------- interfaz
@app.get("/")
async def raiz():
    return FileResponse(RAIZ / "ABRIR.html", media_type="text/html")


@app.get("/productos.js")
async def productos():
    if catalogo.ruta().exists():
        registros = json.loads(catalogo.ruta().read_text(encoding="utf8"))
        script = "const registrosERP=" + json.dumps(registros) + ";"
        script += "window.erpPorClave=new Map(registrosERP.map(r=>[r.clave,r]));"
        script += "const productos=registrosERP.map(r=>[r.clave,r.nombre]);"
        return Response(script, media_type="application/javascript", headers={"Cache-Control":"no-store"})
    return FileResponse(RAIZ / "productos.js", media_type="application/javascript", headers={"Cache-Control":"no-store"})


@app.post("/api/catalogo/importar")
async def importar_catalogo(request: Request, formato: str, aplicar: bool = False):
    if request.headers.get("x-veriux") != "catalogo":
        return JSONResponse({"error":"Abre Veriux en esta computadora."}, status_code=403)
    datos = bytearray()
    async for parte in request.stream():
        if len(datos) + len(parte) > catalogo.MAX_BYTES:
            return JSONResponse({"error":"El archivo supera 16 MB."}, status_code=413)
        datos.extend(parte)
    try:
        registros, total = await asyncio.to_thread(catalogo.leer, bytes(datos), formato)
    except (ValueError, KeyError, BadZipFile, ParseError, OSError) as error:
        return JSONResponse({"error":str(error)}, status_code=400)
    if aplicar:
        await asyncio.to_thread(catalogo.guardar, registros)
    return {"total":total, "disponibles":sum(r["existencia"] > 0 for r in registros),
            "sinExistencia":sum(r["existencia"] == 0 for r in registros),
            "sinPrecio":sum(not r["precio"] for r in registros)}


@app.get("/buscador.js")
async def buscador_js():
    return FileResponse(RAIZ / "buscador.js", media_type="application/javascript")


@app.get("/biblioteca.js")
async def biblioteca_js():
    return FileResponse(RAIZ / "biblioteca.js", media_type="application/javascript")


@app.get("/lote.js")
async def lote_js():
    return FileResponse(RAIZ / "lote.js", media_type="application/javascript")


@app.get("/buscador.css")
async def buscador_css():
    return FileResponse(RAIZ / "buscador.css", media_type="text/css")


@app.get("/popup.js")
async def popup_ext():
    return FileResponse(RAIZ / "extension-chrome" / "popup.js",
                        media_type="application/javascript")


@app.get("/logo.webp")
async def logo():
    return FileResponse(RAIZ / "logo.webp", media_type="image/webp")


# ------------------------------------------------------------------- API
@app.get("/api/estado")
async def estado():
    return {
        "servidor": True,
        "proveedores": [p.ficha() for p in registro.proveedores()],
        "limites": {
            "bytes": seguridad.LIMITE_BYTES,
            "dimension_max": seguridad.DIMENSION_MAX,
            "umbral_baja": seguridad.UMBRAL_BAJA,
            "concurrencia": registro.SemaforoGlobal.maximo,
        },
        "diccionario": consultas._cargar_diccionario(),
    }


@app.get("/api/diccionario")
async def ver_diccionario():
    return {"diccionario": consultas._cargar_diccionario()}


@app.post("/api/diccionario")
async def guardar_diccionario(request: Request):
    cuerpo = await request.json()
    diccionario = cuerpo.get("diccionario")
    if not isinstance(diccionario, dict):
        return JSONResponse({"error": "Diccionario inválido."}, status_code=400)
    return {"diccionario": consultas.guardar_diccionario(diccionario)}


@app.post("/api/consultas")
async def normalizar(request: Request):
    """Normaliza las descripciones del catálogo. Solo se usa texto de producto."""
    cuerpo = await request.json()
    productos = cuerpo.get("productos") or []
    if not isinstance(productos, list):
        return JSONResponse({"error": "Lista de productos inválida."}, status_code=400)
    diccionario = consultas._cargar_diccionario()
    salida = []
    for par in productos[:60]:
        if not isinstance(par, (list, tuple)) or len(par) < 2:
            continue
        clave, descripcion = str(par[0]), str(par[1])
        datos = consultas.construir_consulta(descripcion, diccionario)
        datos["clave"] = clave
        salida.append(datos)
    return {"consultas": salida}


@app.post("/api/buscar")
async def buscar(request: Request):
    """Busca fotografías reales con los proveedores integrados."""
    cuerpo = await request.json()
    consulta = str(cuerpo.get("consulta") or "").strip()
    clave = str(cuerpo.get("clave") or "").strip()
    limite = int(cuerpo.get("limite") or 12)
    if not consulta:
        return JSONResponse({"error": "Falta la consulta."}, status_code=400)
    if len(consulta) > 200:
        return JSONResponse({"error": "Consulta demasiado larga."}, status_code=400)

    cache = _cache_obtener(CACHE_RESULTADOS, clave + "|" + consulta.lower())
    if cache is not None:
        return {"clave": clave, "consulta": consulta, "resultados": cache,
                "enlaces_externos": await _enlaces(consulta), "cache": True}

    resultados, errores = [], []
    for proveedor in registro.integrados():
        if not proveedor.disponible():
            continue
        try:
            async with registro.SemaforoGlobal:
                encontrados = await proveedor.buscar(consulta, limite)
            resultados.extend(r.como_dict() for r in encontrados)
        except httpx.ConnectError:
            errores.append({"proveedor": proveedor.nombre, "tipo": "sin_conexion",
                            "mensaje": "No hay conexión con el buscador."})
        except httpx.HTTPError as exc:
            errores.append({"proveedor": proveedor.nombre, "tipo": "error",
                            "mensaje": f"No se pudo consultar: {exc.__class__.__name__}"})
        except Exception as exc:  # error del proveedor: no detiene el lote
            errores.append({"proveedor": proveedor.nombre, "tipo": "error",
                            "mensaje": str(exc)[:160]})

    vistos, unicos = set(), []
    for resultado in resultados:
        if resultado["url_imagen"] in vistos:
            continue
        vistos.add(resultado["url_imagen"])
        unicos.append(resultado)
    unicos = unicos[:limite]
    _cache_guardar(CACHE_RESULTADOS, clave + "|" + consulta.lower(), unicos)
    return {"clave": clave, "consulta": consulta, "resultados": unicos,
            "enlaces_externos": await _enlaces(consulta), "errores": errores}


async def _enlaces(consulta: str) -> list[dict]:
    """Enlaces preparados a buscadores externos: no son resultados integrados."""
    enlaces = []
    for proveedor in registro.externos():
        url = await proveedor.enlace(consulta)
        if url:
            enlaces.append({"nombre": proveedor.nombre, "url": url,
                            "descripcion": proveedor.descripcion})
    return enlaces


@app.get("/api/enlace")
async def enlace(motor: str, consulta: str):
    consulta = (consulta or "").strip()[:200]
    for proveedor in registro.externos():
        if proveedor.nombre.lower().startswith(motor.lower()):
            return {"nombre": proveedor.nombre, "url": await proveedor.enlace(consulta)}
    return JSONResponse({"error": "Motor desconocido."}, status_code=404)


@app.get("/api/imagen")
async def imagen(url: str, maximo: int = Query(0, alias="max")):
    """Descarga una imagen pública y la sirve desde este mismo origen.

    Se usa para miniaturas y para llevar la imagen al lienzo sin Mancharlo
    (la página y la imagen vienen del mismo origen).
    """
    if not url:
        return JSONResponse({"error": "Falta la URL."}, status_code=400)
    clave = url + "|" + str(maximo)
    guardado = _cache_obtener(CACHE_IMAGENES, clave)
    if guardado is None:
        try:
            datos, _mime, _final = await seguridad.descargar(url)
        except seguridad.DestinoInseguro as exc:
            return JSONResponse({"error": str(exc), "tipo": "destino"}, status_code=400)
        except seguridad.ContenidoInvalido as exc:
            return JSONResponse({"error": str(exc), "tipo": "contenido"}, status_code=400)
        except httpx.ConnectError:
            return JSONResponse({"error": "Sin conexión con el servidor de la imagen.",
                                 "tipo": "sin_conexion"}, status_code=502)
        except httpx.HTTPError as exc:
            return JSONResponse({"error": f"Error de red: {exc.__class__.__name__}",
                                 "tipo": "red"}, status_code=502)
        try:
            info = seguridad.validar_imagen(datos)
        except seguridad.ContenidoInvalido as exc:
            return JSONResponse({"error": str(exc), "tipo": "contenido"}, status_code=400)
        ancho, alto = info.ancho, info.alto
        if maximo and max(ancho, alto) > maximo:
            escala = maximo / max(ancho, alto)
            nuevo = (max(1, int(ancho * escala)), max(1, int(alto * escala)))
            try:
                with Image.open(io.BytesIO(datos)) as imagen_pil:
                    imagen_pil.thumbnail(nuevo, Image.LANCZOS)
                    buffer = io.BytesIO()
                    formato = (imagen_pil.format or "PNG").upper()
                    if formato not in ("JPEG", "PNG", "WEBP"):
                        formato = "PNG"
                    imagen_pil.convert("RGB" if formato == "JPEG" else "RGBA").save(
                        buffer, format=formato)
                datos = buffer.getvalue()
            except Exception:
                pass  # si no se puede reducir se entrega el original
        mime = seguridad.MIME_POR_FORMATO.get(info.formato, "application/octet-stream")
        _cache_guardar(CACHE_IMAGENES, clave, (datos, mime, ancho, alto))
        guardado = (datos, mime, ancho, alto)
    datos, mime, ancho, alto = guardado
    return Response(content=datos, media_type=mime, headers={
        "X-Ancho": str(ancho),
        "X-Alto": str(alto),
        "Cache-Control": "public, max-age=3600",
    })


@app.post("/api/validar")
async def validar(request: Request):
    """Valida el contenido real de una imagen subida o pegada."""
    datos = await request.body()
    try:
        info = seguridad.validar_imagen(datos)
    except seguridad.ContenidoInvalido as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    return {"ok": True, **info.como_dict()}


# ------------------------------------------------------- biblioteca (U02C)
@app.get("/api/biblioteca/estado")
async def biblioteca_estado():
    return {"ok": True, "directorio": str(biblioteca.directorio_datos())}


@app.get("/api/biblioteca/buscar")
async def biblioteca_buscar(clave: str = "", descripcion: str = "",
                            filtro: str = "todas"):
    try:
        resultados = biblioteca.buscar(clave, descripcion, filtro)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"resultados": resultados}


@app.get("/api/biblioteca/principales")
async def biblioteca_principales(claves: str = ""):
    """Fotografía principal aprobada por clave, separadas por coma."""
    lista = [c.strip() for c in claves.split(",") if c.strip()]
    return {"principales": biblioteca.principales(lista)}


@app.get("/api/biblioteca/indicadores")
async def biblioteca_indicadores(claves: str = ""):
    lista = [c.strip() for c in claves.split(",") if c.strip()]
    return biblioteca.indicadores(lista)


@app.get("/api/biblioteca/revision")
async def biblioteca_revision(clave: str = "", descripcion: str = ""):
    cambio = biblioteca.marcar_revision_si_cambio(clave, descripcion)
    return {"cambio": cambio}


@app.post("/api/biblioteca/guardar")
async def biblioteca_guardar(request: Request):
    """Incorpora una fotografía y la asocia a una clave.

    El cuerpo es binario; clave, descripción, nombre y procedencia llegan
    en cabeceras. Nunca se aceptan rutas del cliente: el nombre interno
    se genera en el servidor."""
    datos = await request.body()
    clave = (request.query_params.get("clave") or request.headers.get("x-veriux-clave") or "").strip()
    descripcion = (request.query_params.get("descripcion") or request.headers.get("x-veriux-descripcion") or "").strip()[:500]
    nombre = (request.query_params.get("nombre") or request.headers.get("x-veriux-nombre") or "fotografia").strip()[:255]
    procedencia = (request.headers.get("x-veriux-procedencia") or "archivo").strip()[:40]
    url_origen = (request.headers.get("x-veriux-url") or None)
    licencia = (request.headers.get("x-veriux-licencia") or None)
    if not clave:
        return JSONResponse({"error": "Falta la clave del producto."}, status_code=400)
    try:
        registro_foto = biblioteca.incorporar(
            datos, clave, descripcion, nombre, procedencia,
            url_origen, licencia, aprobada=False)
    except seguridad.ContenidoInvalido as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"ok": True, "foto": registro_foto}


@app.post("/api/biblioteca/aprobar")
async def biblioteca_aprobar(request: Request):
    cuerpo = await request.json()
    try:
        f = biblioteca.aprobar(str(cuerpo["foto_id"]), str(cuerpo["clave"]))
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"ok": True, "foto": f}


@app.post("/api/biblioteca/principal")
async def biblioteca_principal(request: Request):
    cuerpo = await request.json()
    try:
        f = biblioteca.principal(str(cuerpo["foto_id"]), str(cuerpo["clave"]))
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"ok": True, "foto": f}


@app.post("/api/biblioteca/desasociar")
async def biblioteca_desasociar(request: Request):
    cuerpo = await request.json()
    try:
        biblioteca.desasociar(str(cuerpo["foto_id"]), str(cuerpo["clave"]))
    except (KeyError, ValueError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return {"ok": True}


@app.get("/api/biblioteca/imagen/{foto_id}/{tipo}")
async def biblioteca_imagen(foto_id: str, tipo: str):
    """Sirve original (proc), procesada o miniatura desde el disco local.
    Nunca hace solicitudes externas."""
    if tipo not in ("mini", "proc", "orig"):
        return JSONResponse({"error": "Tipo inválido."}, status_code=400)
    try:
        fila = biblioteca.conectar().execute(
            "SELECT archivo_mini,archivo_proc,archivo FROM fotos WHERE id=?",
            (foto_id,)).fetchone()
    except Exception:
        return JSONResponse({"error": "La fotografía no existe."}, status_code=404)
    if not fila:
        return JSONResponse({"error": "La fotografía no existe."}, status_code=404)
    archivo = {"mini": fila["archivo_mini"], "proc": fila["archivo_proc"],
               "orig": fila["archivo"]}[tipo]
    try:
        ruta = biblioteca.ruta_relativa(archivo, tipo if tipo != "orig" else "orig")
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    ext = ruta.suffix.lstrip(".").lower()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp"}.get(ext, "application/octet-stream")
    return FileResponse(ruta, media_type=mime,
                        headers={"Cache-Control": "private, max-age=3600"})


# ------------------------------------------- extensión Chrome (U02C.1)
def _token_petición(request: Request) -> str:
    return (request.headers.get("x-veriux-token") or "").strip()


def _no_autorizado():
    return JSONResponse(
        {"error": "Extensión no vinculada. Copia el código desde Veriux "
                  "(botón «Vincular extensión») y pégalo en la extensión."},
        status_code=403)


@app.get("/api/ext/token")
async def ext_token(x_token: str = ""):
    """Lee el token actual SOLO si quien pregunta ya lo conoce (tras una
    revocación, para volver a copiarlo). Nunca lo entrega sin credencial."""
    if not ext.validar(x_token):
        return JSONResponse({"error": "Sin autorización para leer el token."},
                            status_code=403)
    return {"token": ext.obtener()}


@app.post("/api/ext/vincular")
async def ext_vincular(request: Request):
    """Confirma que la extensión tiene el token correcto (código pegado por
    Vero). No revela el token; solo lo valida."""
    cuerpo = await request.json()
    if not ext.validar(str(cuerpo.get("token") or "")):
        return JSONResponse({"ok": False, "error": "Código de vinculación "
                             "incorrecto o caducado (revoca y vuelve a "
                             "copiar)."}, status_code=403)
    return {"ok": True, "directorio": str(biblioteca.directorio_datos())}


@app.post("/api/ext/revocar")
async def ext_revocar(request: Request):
    """Revoca el token vigente y genera uno nuevo (solo desde la misma
    máquina; el navegador de la extensión queda desvinculado)."""
    cuerpo = await request.json()
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    ext.revocar()
    return {"ok": True}


@app.get("/api/ext/token-visible")
async def ext_token_visible(request: Request):
    """Devuelve el token SÓLO cuando la petición proviene de la propia
    interfaz Veriux servida por este servidor (sin cabecera Origin externa
    y con el middleware de host ya validado). La extensión NUNCA debe usar
    este endpoint: valida con /api/ext/vincular."""
    origen = request.headers.get("origin")
    if origen:  # la extensión envía Origin chrome-extension://…
        base = origen.split("://")[-1].split(":")[0].lower()
        if base not in ("127.0.0.1", "localhost"):
            return JSONResponse({"error": "Solo la interfaz local puede "
                                 "mostrar el código de vinculación."},
                                status_code=403)
    return {"token": ext.obtener()}


@app.post("/api/ext/bandeja")
async def ext_bandeja(request: Request):
    """Productos de la bandeja enviados por Veriux para la sesión de lote:
    clave, descripción, consulta preparada y si ya tienen foto aprobada."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    cuerpo = await request.json()
    productos = cuerpo.get("productos") or []
    if not isinstance(productos, list):
        return JSONResponse({"error": "Lista de productos inválida."},
                            status_code=400)
    claves = [str(p.get("clave") or "").strip() for p in productos[:10]
              if isinstance(p, dict) and str(p.get("clave") or "").strip()]
    principales = biblioteca.principales(claves)
    salida = []
    for p in productos[:10]:
        clave = str(p.get("clave") or "").strip()
        if not clave:
            continue
        salida.append({
            "clave": clave,
            "descripcion": str(p.get("descripcion") or "")[:500],
            "consulta": str(p.get("consulta") or "")[:200],
            "con_foto": clave in principales,
            "foto_id": principales[clave]["foto_id"] if clave in principales else None,
        })
    return {"productos": salida, "pendientes": sum(
        1 for p in salida if not p["con_foto"])}


@app.post("/api/ext/guardar")
async def ext_guardar(request: Request):
    """Guarda en la biblioteca una imagen capturada por la extensión.
    Cuerpo binario; metadatos en cabeceras. El token va en x-veriux-token.
    La fotografía entra PENDIENTE de aprobación (nunca se aprueba sola);
    Vero la aprueba después desde Veriux."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    datos = await request.body()
    clave = (request.headers.get("x-veriux-clave") or "").strip()[:120]
    descripcion = (request.headers.get("x-veriux-descripcion") or "").strip()[:500]
    nombre = (request.headers.get("x-veriux-nombre") or "fotografia").strip()[:255]
    url_origen = (request.headers.get("x-veriux-url") or None)
    sesion = (request.headers.get("x-veriux-sesion") or "")[:40]
    operacion = (request.headers.get("x-veriux-operacion") or "")[:64]
    if not clave:
        return JSONResponse({"error": "Falta la clave del producto."},
                            status_code=400)
    try:
        registro_foto = biblioteca.incorporar(
            datos, clave, descripcion, nombre, "extension",
            url_origen, None, aprobada=False)
    except seguridad.ContenidoInvalido as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    # idempotencia: la misma operación no crea una segunda asociación
    return {"ok": True, "foto": registro_foto, "sesion": sesion,
            "operacion": operacion}


# ------------------------------- sesión de búsqueda (U02C.1-R01B.1)
# El servicio es la autoridad del estado del lote; SQLite lo conserva.
# Rutas /api/lote/*: solo la interfaz local (las valida el middleware de
# host y origen). Rutas /api/ext/lote/*: la extensión, con token.
def _error_lote(exc: lote.ErrorLote):
    return JSONResponse({"error": exc.mensaje}, status_code=exc.codigo)


async def _cuerpo(request: Request) -> dict:
    try:
        cuerpo = await request.json()
    except Exception:
        return {}
    return cuerpo if isinstance(cuerpo, dict) else {}


# ---------------------------------------------- interfaz local
@app.post("/api/lote/crear")
async def lote_crear(request: Request):
    """Crea el lote desde la interfaz local. Un solo lote sin finalizar
    por instalación, máximo 10 productos, sin claves duplicadas y en el
    orden original de la bandeja. No guarda precios ni costos."""
    cuerpo = await _cuerpo(request)
    try:
        return lote.crear(cuerpo.get("productos") or [])
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.get("/api/lote/vigente")
async def lote_vigente():
    """Lote no finalizado (el único que puede existir por instalación)."""
    return {"lote": lote.vigente()}


@app.get("/api/lote/{lote_id}")
async def lote_detalle(lote_id: str):
    """Lote por identificador: estado, productos en orden y progreso."""
    try:
        return lote.obtener(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.get("/api/lote/{lote_id}/resumen")
async def lote_resumen(lote_id: str):
    """Totales del lote: pendientes, en búsqueda, capturados, reutilizados,
    omitidos, producto actual y porcentaje de avance."""
    try:
        return lote.resumen(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/iniciar")
async def lote_iniciar(lote_id: str):
    try:
        return lote.iniciar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/pausar")
async def lote_pausar(lote_id: str):
    try:
        return lote.pausar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/continuar")
async def lote_continuar(lote_id: str):
    try:
        return lote.continuar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/cancelar")
async def lote_cancelar(lote_id: str):
    try:
        return lote.cancelar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/omitir")
async def lote_omitir(lote_id: str, request: Request):
    """Omite un producto pendiente del lote."""
    cuerpo = await _cuerpo(request)
    try:
        return lote.omitir(lote_id, str(cuerpo.get("clave") or ""))
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/lote/{lote_id}/consulta")
async def lote_consulta(lote_id: str, request: Request):
    """Cambia la consulta de búsqueda de un producto del lote."""
    cuerpo = await _cuerpo(request)
    try:
        return lote.modificar_consulta(
            lote_id, str(cuerpo.get("clave") or ""),
            str(cuerpo.get("consulta") or ""))
    except lote.ErrorLote as exc:
        return _error_lote(exc)


# ------------------------------------------------- extensión Chrome
@app.get("/api/ext/lote/vigente")
async def ext_lote_vigente(request: Request):
    """Lote vigente que la extensión debe seguir. Requiere token."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    return {"lote": lote.vigente()}


@app.get("/api/ext/lote/{lote_id}")
async def ext_lote_detalle(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.obtener(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.get("/api/ext/lote/{lote_id}/resumen")
async def ext_lote_resumen(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.resumen(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/siguiente")
async def ext_lote_siguiente(lote_id: str, request: Request):
    """Siguiente producto pendiente. Si ya hay uno en búsqueda se devuelve
    el mismo: un doble clic no avanza dos posiciones."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.siguiente(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/iniciar")
async def ext_lote_iniciar(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.iniciar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/pausar")
async def ext_lote_pausar(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.pausar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/continuar")
async def ext_lote_continuar(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.continuar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/cancelar")
async def ext_lote_cancelar(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    try:
        return lote.cancelar(lote_id)
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/omitir")
async def ext_lote_omitir(lote_id: str, request: Request):
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    cuerpo = await _cuerpo(request)
    try:
        return lote.omitir(lote_id, str(cuerpo.get("clave") or ""))
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/consulta")
async def ext_lote_consulta(lote_id: str, request: Request):
    """Cambia la consulta de búsqueda de un producto del lote (repetir
    búsqueda desde la extensión). La cambia el servidor: la extensión no
    guarda estado del lote."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    cuerpo = await _cuerpo(request)
    try:
        return lote.modificar_consulta(
            lote_id, str(cuerpo.get("clave") or ""),
            str(cuerpo.get("consulta") or ""))
    except lote.ErrorLote as exc:
        return _error_lote(exc)


@app.post("/api/ext/lote/{lote_id}/captura")
async def ext_lote_captura(lote_id: str, request: Request):
    """Registra la fotografía capturada de un producto del lote.

    Cuerpo binario con cabeceras x-veriux-clave, x-veriux-operacion y
    x-veriux-token; opcionalmente x-veriux-foto-id para reutilizar una
    fotografía ya guardada (debe estar asociada a esa clave). La fotografía
    entra PENDIENTE de aprobación comercial: CAPTURED no es foto aprobada.
    Si el guardado falla, el producto NO se marca CAPTURED."""
    if not ext.validar(_token_petición(request)):
        return _no_autorizado()
    datos = await request.body()
    clave = (request.headers.get("x-veriux-clave") or "").strip()[:120]
    operacion = (request.headers.get("x-veriux-operacion") or "").strip()[:64]
    nombre = (request.headers.get("x-veriux-nombre") or "captura").strip()[:255]
    descripcion = (request.headers.get("x-veriux-descripcion") or "").strip()[:500]
    url_origen = (request.headers.get("x-veriux-url") or None)
    foto_id = (request.headers.get("x-veriux-foto-id") or "").strip()[:64]
    if not clave:
        return JSONResponse({"error": "Falta la clave del producto."},
                            status_code=400)
    if datos and foto_id:
        return JSONResponse({"error": "Indica la imagen o la fotografía, "
                            "no las dos."}, status_code=400)
    try:
        return lote.capturar(
            lote_id, clave, operacion,
            datos=datos if datos else None,
            foto_id=foto_id or None, descripcion=descripcion,
            nombre=nombre, url_origen=url_origen)
    except lote.ErrorLote as exc:
        return _error_lote(exc)
    except seguridad.ContenidoInvalido as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


app.include_router(brave.router)
app.include_router(entrega.router)
app.include_router(familias.router)


@app.get("/fotografias.js")
async def fotografias_js():
    return FileResponse(RAIZ / "fotografias.js", media_type="application/javascript")


@app.get("/revision.js")
async def revision_js():
    return FileResponse(RAIZ / "revision.js", media_type="application/javascript")


@app.get("/familias.js")
async def familias_js():
    return FileResponse(RAIZ / "familias.js", media_type="application/javascript")
