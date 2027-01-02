"""Archivo local de diseños y fechas de publicación confirmadas por Vero."""
from datetime import date, datetime, time as hora, timedelta
from pydantic import BaseModel, Field
from hashlib import sha256
from uuid import uuid5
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
    db.executescript("""
        CREATE TABLE IF NOT EXISTS agenda(id TEXT PRIMARY KEY, fecha TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS papelera(id TEXT PRIMARY KEY, eliminada INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS emisiones(
            operacion TEXT PRIMARY KEY, id TEXT NOT NULL, fecha TEXT NOT NULL,
            programada TEXT, canales TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS emisiones_diseno ON emisiones(id,fecha);
        CREATE INDEX IF NOT EXISTS emisiones_fecha ON emisiones(fecha);
        CREATE TABLE IF NOT EXISTS huellas(id TEXT PRIMARY KEY, firma TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS migraciones(nombre TEXT PRIMARY KEY);
    """)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM migraciones WHERE nombre='historial-v1'").fetchone():
            db.execute("""INSERT OR IGNORE INTO emisiones
                SELECT id,id,date(publicada,'unixepoch','localtime'),NULL,'[]'
                FROM publicaciones WHERE publicada IS NOT NULL""")
            db.execute("INSERT INTO migraciones VALUES ('historial-v1')")
        vencidos = "SELECT id FROM papelera WHERE eliminada <= ?"
        corte = (int(time.time())-PLAZO,)
        if db.execute(vencidos+" LIMIT 1", corte).fetchone():
            for tabla, campo in (("huellas","id"),("agenda","id"),("emisiones","id"),("claves","publicacion"),("publicaciones","id")):
                db.execute(f"DELETE FROM {tabla} WHERE {campo} IN ({vencidos})", corte)
            db.execute("DELETE FROM papelera WHERE eliminada <= ?", corte)
    return db


def exigir_interfaz(request):
    if request.headers.get("x-veriux") != "publicaciones":
        raise HTTPException(403, "Abre Veriux en esta computadora.")


@router.get("")
def listar(offset: int = 0, papelera: bool = False):
    with closing(conexion()) as db:
        filas = db.execute("""SELECT p.id,nombre,creada,publicada,a.fecha AS proxima,
            (SELECT count(*) FROM emisiones e WHERE e.id=p.id) AS veces,
            (SELECT max(fecha) FROM emisiones e WHERE e.id=p.id) AS ultima
            FROM publicaciones p LEFT JOIN agenda a ON a.id=p.id
            WHERE (p.id IN (SELECT id FROM papelera))=?
            ORDER BY creada DESC,p.rowid DESC LIMIT 25 OFFSET ?""",(papelera,max(0,offset))).fetchall()
        return [dict(f) for f in filas]


@router.get("/indice")
def indice(papelera: bool = False):
    """Índice sin PNG para filtrar y seleccionar a través de todas las páginas."""
    with closing(conexion()) as db, db:
        # La miniatura incluye la foto, la disposición y el texto del diseño final.
        for r in db.execute("SELECT id,mini FROM publicaciones WHERE id NOT IN (SELECT id FROM huellas)"):
            db.execute("INSERT OR IGNORE INTO huellas VALUES (?,?)",(r["id"],sha256(r["mini"]).hexdigest()))
        filas=db.execute("""WITH uso AS (
            SELECT c.clave,MAX(e.fecha) ultima FROM claves c JOIN emisiones e ON c.publicacion=e.id GROUP BY c.clave
        ), rotacion AS (
            SELECT c.publicacion,CASE WHEN COUNT(u.ultima)=COUNT(*) THEN MIN(u.ultima) END rotacion
            FROM claves c LEFT JOIN uso u ON c.clave=u.clave GROUP BY c.publicacion
        ), historia AS (
            SELECT id,COUNT(*) veces,MAX(fecha) ultima FROM emisiones GROUP BY id
        )
        SELECT p.id,nombre,creada,date(creada,'unixepoch','localtime') dia,
               a.fecha proxima,h.ultima,COALESCE(h.veces,0) veces,rotacion,firma
        FROM publicaciones p JOIN huellas f ON f.id=p.id
        LEFT JOIN agenda a ON a.id=p.id LEFT JOIN historia h ON h.id=p.id
        LEFT JOIN rotacion r ON r.publicacion=p.id
        WHERE (p.id IN (SELECT id FROM papelera))=? ORDER BY p.creada DESC,p.rowid DESC""",(papelera,))
        return [dict(f) for f in filas]


@router.get("/usadas")
def usadas():
    with closing(conexion()) as db:
        filas = db.execute("""SELECT clave,MAX(publicada) AS ultima
            FROM claves JOIN publicaciones ON publicaciones.id=claves.publicacion
            WHERE publicada IS NOT NULL GROUP BY clave""")
        return {"desde": int(time.time()) - PLAZO, "fechas":dict(filas)}


class Movimiento(BaseModel):
    ids: list[UUID] = Field(min_length=1, max_length=100000)
    restaurar: bool = False


class Cita(BaseModel):
    fecha: date
    continuar: bool = False


class Emision(BaseModel):
    fecha: date
    canales: list[str]
    operacion: UUID


def activo(db, registro):
    if not db.execute("SELECT 1 FROM publicaciones WHERE id=? AND id NOT IN (SELECT id FROM papelera)",(registro,)).fetchone():
        raise HTTPException(404,"Esta publicación ya no está disponible.")


@router.post("/papelera")
def mover(datos: Movimiento, request: Request):
    exigir_interfaz(request)
    with closing(conexion()) as db, db:
        for identificador in set(datos.ids):
            registro=str(identificador)
            if datos.restaurar:
                db.execute("DELETE FROM papelera WHERE id=?", (registro,))
            else:
                db.execute("""INSERT OR IGNORE INTO papelera SELECT id,? FROM publicaciones WHERE id=?""",
                           (int(time.time()),registro))
    return {"ok":True}


def reciente(db, registro, datos):
    return db.execute("""SELECT MAX(e.fecha) FROM emisiones e JOIN claves c ON c.publicacion=e.id
        WHERE c.clave IN (SELECT clave FROM claves WHERE publicacion=?)
        AND e.fecha BETWEEN ? AND ?""",(registro,(datos.fecha-timedelta(days=29)).isoformat(),datos.fecha.isoformat())).fetchone()[0]


def emitir(db, registro, datos):
    canales=sorted(set(datos.canales))
    anterior=db.execute("SELECT id,fecha,canales FROM emisiones WHERE operacion=?",(str(datos.operacion),)).fetchone()
    evento=(registro,datos.fecha.isoformat(),json.dumps(canales))
    if anterior:
        if tuple(anterior)!=evento:
            raise HTTPException(409,"Esta operación ya registró otra publicación.")
        return
    cita=db.execute("SELECT fecha FROM agenda WHERE id=?",(registro,)).fetchone()
    db.execute("INSERT INTO emisiones(operacion,id,fecha,canales,programada) VALUES (?,?,?,?,?)",
               (str(datos.operacion),*evento,cita[0] if cita else None))
    db.execute("DELETE FROM agenda WHERE id=?",(registro,))
    instante=int(datetime.combine(datos.fecha,hora.min).timestamp())
    db.execute("UPDATE publicaciones SET publicada=MAX(COALESCE(publicada,0),?) WHERE id=?",(instante,registro))


class Lote(BaseModel):
    ids: list[UUID] = Field(min_length=1, max_length=100000)
    accion: str
    fecha: date
    canales: list[str] = Field(default_factory=list)
    operacion: UUID
    continuar: bool = False


def procesar(db, registros, datos, publicar):
    if publicar:
        canales=sorted(set(datos.canales))
        if datos.fecha>date.today() or not canales or set(canales)-{"estado","canal","mensaje"}:
            raise HTTPException(400,"Indica una fecha hasta hoy y al menos un canal válido.")
    elif datos.fecha<date.today():
        raise HTTPException(400,"Elige hoy o una fecha futura.")
    db.execute("BEGIN IMMEDIATE")
    for registro in registros:
        activo(db,registro)
        if not publicar and not datos.continuar:
            ultima=reciente(db,registro,datos)
            if ultima:
                return {"aviso":ultima}
    for registro in registros:
        if publicar:
            operacion=uuid5(datos.operacion,registro) if isinstance(datos,Lote) else datos.operacion
            emitir(db,registro,Emision(fecha=datos.fecha,canales=canales,operacion=operacion))
        else:
            db.execute("INSERT OR REPLACE INTO agenda(id,fecha) VALUES (?,?)",(registro,datos.fecha.isoformat()))
    return {"ok":True}


@router.post("/lote")
def aplicar_lote(datos: Lote, request: Request):
    exigir_interfaz(request)
    if datos.accion not in ("publicar","programar"):
        raise HTTPException(400,"Acción desconocida.")
    with closing(conexion()) as db, db:
        return procesar(db,list(dict.fromkeys(map(str,datos.ids))),datos,datos.accion=="publicar")


@router.post("/{registro}/programar")
def programar(registro: UUID, datos: Cita, request: Request):
    exigir_interfaz(request)
    with closing(conexion()) as db, db:
        return procesar(db,[str(registro)],datos,False)


@router.post("/{registro}/emisiones")
def registrar_emision(registro: UUID, datos: Emision, request: Request):
    exigir_interfaz(request)
    with closing(conexion()) as db, db:
        return procesar(db,[str(registro)],datos,True)


@router.get("/calendario")
def calendario(desde: date, hasta: date):
    if desde>hasta:
        raise HTTPException(400,"La fecha inicial debe ser anterior o igual a la final.")
    with closing(conexion()) as db:
        filas=db.execute("""SELECT p.id,p.nombre,k.fecha,k.estado,k.canales,k.real FROM publicaciones p JOIN
          (SELECT id,fecha,'Pendiente' estado,'[]' canales,NULL real FROM agenda
           UNION ALL SELECT id,COALESCE(programada,fecha),'Publicada',canales,fecha FROM emisiones) k ON k.id=p.id
           WHERE k.fecha BETWEEN ? AND ? AND p.id NOT IN (SELECT id FROM papelera)
           ORDER BY k.fecha,p.nombre""",(desde.isoformat(),hasta.isoformat()))
        return [dict(f) for f in filas]


@router.get("/{registro}/historial")
def historial(registro: UUID):
    with closing(conexion()) as db:
        return [dict(f) for f in db.execute("SELECT fecha,programada,canales FROM emisiones WHERE id=? ORDER BY fecha DESC,rowid DESC",(str(registro),))]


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
        db.execute("BEGIN IMMEDIATE")
        activo(db,str(registro))
        cursor = db.execute("UPDATE publicaciones SET publicada=COALESCE(publicada,?) WHERE id=?",
                            (int(time.time()),str(registro)))
        if not cursor.rowcount:
            raise HTTPException(404,"Diseño inexistente.")
        db.execute("""INSERT OR IGNORE INTO emisiones SELECT id,id,date(publicada,'unixepoch','localtime'),NULL,'[]' FROM publicaciones
                      WHERE id=? AND NOT EXISTS (SELECT 1 FROM emisiones WHERE id=?)""",(str(registro),str(registro)))
    return {"ok":True}
