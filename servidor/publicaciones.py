"""Archivo local de diseños y fechas de publicación confirmadas por Vero."""
import json
import sqlite3
import time
from contextlib import closing
from io import BytesIO
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from PIL import Image

from .biblioteca import directorio_datos

router = APIRouter(prefix="/api/publicaciones")
PLAZO = 30 * 24 * 3600


def conexion():
    carpeta = directorio_datos()
    carpeta.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(carpeta / "publicaciones.db", timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS publicaciones(
            id TEXT PRIMARY KEY, nombre TEXT NOT NULL, creada INTEGER NOT NULL,
            publicada INTEGER, png BLOB NOT NULL, mini BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS claves(
            publicacion TEXT NOT NULL, clave TEXT NOT NULL,
            PRIMARY KEY(publicacion,clave));
        CREATE INDEX IF NOT EXISTS por_fecha ON publicaciones(creada);
        CREATE INDEX IF NOT EXISTS por_publicacion ON publicaciones(publicada);
    """)
    return db


def exigir_interfaz(request):
    if request.headers.get("x-veriux") != "publicaciones":
        raise HTTPException(403, "Abre Veriux en esta computadora.")


@router.get("")
def listar(offset: int = 0):
    with closing(conexion()) as db:
        filas = db.execute("""SELECT id,nombre,creada,publicada FROM publicaciones
            ORDER BY creada DESC,rowid DESC LIMIT 25 OFFSET ?""", (max(0, offset),)).fetchall()
        return [dict(f) for f in filas]


@router.get("/usadas")
def usadas():
    with closing(conexion()) as db:
        filas = db.execute("""SELECT clave,MAX(publicada) AS ultima
            FROM claves JOIN publicaciones ON publicaciones.id=claves.publicacion
            WHERE publicada IS NOT NULL GROUP BY clave""")
        return {"desde": int(time.time()) - PLAZO, "fechas":dict(filas)}


@router.post("/{registro}")
async def guardar(registro: UUID, request: Request):
    exigir_interfaz(request)
    try:
        meta = json.loads(unquote(request.headers["x-diseno"]))
        claves, nombre = meta["claves"], meta["nombre"]
        if not isinstance(nombre,str) or not nombre.strip() or not isinstance(claves,list) or not claves:
            raise ValueError()
        if not all(isinstance(k,str) and k.strip() for k in claves):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Faltan datos del diseño.")
    datos = bytearray()
    async for parte in request.stream():
        if len(datos) + len(parte) > 12*1024*1024:
            raise HTTPException(413,"La imagen supera 12 MB.")
        datos.extend(parte)
    try:
        with Image.open(BytesIO(datos)) as img:
            if img.format != "PNG" or img.size != (1080,1920):
                raise ValueError()
            img.thumbnail((180,320))
            mini = BytesIO()
            img.convert("RGB").save(mini, "JPEG", quality=80)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "El diseño debe ser un PNG de 1080 × 1920.")
    with closing(conexion()) as db, db:
        db.execute("INSERT OR IGNORE INTO publicaciones VALUES (?,?,?,NULL,?,?)",
                   (str(registro),nombre,int(time.time()),datos,mini.getvalue()))
        if db.execute("SELECT changes()").fetchone()[0]:
            db.executemany("INSERT INTO claves VALUES (?,?)",
                           [(str(registro),k) for k in set(claves)])
    return {"ok":True}


@router.get("/{registro}/imagen")
def imagen(registro: UUID, miniatura: bool = False):
    columna = "mini" if miniatura else "png"
    with closing(conexion()) as db:
        fila = db.execute(f"SELECT {columna} FROM publicaciones WHERE id=?", (str(registro),)).fetchone()
        if not fila:
            raise HTTPException(404, "Diseño inexistente.")
        return Response(fila[0],media_type="image/jpeg" if miniatura else "image/png")


@router.post("/{registro}/publicar")
def publicar(registro: UUID, request: Request):
    exigir_interfaz(request)
    with closing(conexion()) as db, db:
        cursor = db.execute("UPDATE publicaciones SET publicada=COALESCE(publicada,?) WHERE id=?",
                            (int(time.time()),str(registro)))
        if not cursor.rowcount:
            raise HTTPException(404,"Diseño inexistente.")
    return {"ok":True}
