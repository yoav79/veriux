"""Biblioteca permanente de fotografías (U02C).

SQLite + archivos en disco. Los datos operativos viven FUERA del código:
  Windows:  %LOCALAPPDATA%/Veriux/
  Linux:    ~/.local/share/veriux/
  Override: VERIUX_DATA_DIR

Estructura:
  veriux.db
  imagenes/originales/
  imagenes/miniaturas/
  imagenes/procesadas/

Inicialización idempotente. Nunca borra datos al reiniciar.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from PIL import Image

from . import seguridad

MINIATURA = 320
PROCESADA = 1600

LOCK = threading.Lock()
_conn: sqlite3.Connection | None = None


# ------------------------------------------------------------- ubicación
def directorio_datos() -> Path:
    env = os.environ.get("VERIUX_DATA_DIR")
    if env:
        ruta = Path(env)
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        ruta = Path(base) / "Veriux"
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        ruta = Path(base) / "veriux"
    return ruta


def _sub(carpetas: list[str]) -> Path:
    ruta = directorio_datos()
    for carpeta in carpetas:
        ruta = ruta / carpeta
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def ruta_db() -> Path:
    return _sub([]) / "veriux.db"


def ruta_originales() -> Path:
    return _sub(["imagenes", "originales"])


def ruta_miniaturas() -> Path:
    return _sub(["imagenes", "miniaturas"])


def ruta_procesadas() -> Path:
    return _sub(["imagenes", "procesadas"])


ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos (
  id TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL UNIQUE,
  formato TEXT NOT NULL,
  ancho INTEGER NOT NULL,
  alto INTEGER NOT NULL,
  bytes INTEGER NOT NULL,
  archivo TEXT NOT NULL,
  archivo_mini TEXT NOT NULL,
  archivo_proc TEXT NOT NULL,
  procedencia TEXT NOT NULL DEFAULT 'archivo',
  url_origen TEXT,
  licencia TEXT,
  incorporada TEXT NOT NULL,
  aprobada INTEGER NOT NULL DEFAULT 0,
  fecha_aprobacion TEXT
);
CREATE TABLE IF NOT EXISTS asociaciones (
  id TEXT PRIMARY KEY,
  foto_id TEXT NOT NULL REFERENCES fotos(id),
  clave TEXT NOT NULL,
  descripcion TEXT NOT NULL,
  nombre_archivo TEXT NOT NULL,
  principal INTEGER NOT NULL DEFAULT 0,
  revisar INTEGER NOT NULL DEFAULT 0,
  creada TEXT NOT NULL,
  aprobada INTEGER NOT NULL DEFAULT 0,
  fecha_aprobacion TEXT,
  UNIQUE (foto_id, clave)
);
CREATE INDEX IF NOT EXISTS idx_asoc_clave ON asociaciones(clave);
"""


def conectar() -> sqlite3.Connection:
    """Conexión única por proceso; inicialización idempotente."""
    global _conn
    with LOCK:
        if _conn is None:
            ruta_db()  # asegura directorios
            _conn = sqlite3.connect(ruta_db(), check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA foreign_keys=ON")
            _conn.executescript(ESQUEMA)
            _conn.commit()
        return _conn


# ------------------------------------------------------------------ util
def _ahora() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _nuevo_id() -> str:
    return uuid.uuid4().hex[:16]


def nombre_seguro(ext: str) -> str:
    """Nombre interno generado, nunca tomado del cliente."""
    return uuid.uuid4().hex + "." + ext.lower()


def guardar_archivos(datos: bytes, info: seguridad.ImagenValidada) -> dict:
    """Guarda original + miniatura + procesada. Idempotente por hash:
    si el contenido ya existe, devuelve el registro de archivos sin reescribir."""
    sha = hashlib.sha256(datos).hexdigest()
    existente = conectar().execute(
        "SELECT * FROM fotos WHERE sha256=?", (sha,)).fetchone()
    if existente:
        return {"sha256": sha, "archivo": existente["archivo"],
                "archivo_mini": existente["archivo_mini"],
                "archivo_proc": existente["archivo_proc"]}

    ext = info.formato.lower()
    orig = ruta_originales() / nombre_seguro(ext)
    mini = ruta_miniaturas() / nombre_seguro(ext)
    proc = ruta_procesadas() / nombre_seguro(ext)
    orig.write_bytes(datos)  # original se preserva intacto
    with Image.open(orig) as im:
        for destino, maximo in ((mini, MINIATURA), (proc, PROCESADA)):
            copia = im.convert("RGB") if im.mode not in ("RGB", "RGBA", "L") else im.copy()
            copia.thumbnail((maximo, maximo))
            if ext == "png":
                copia.save(destino, "PNG")
            else:
                copia.save(destino, "JPEG", quality=90)
    return {"sha256": sha, "archivo": orig.name,
            "archivo_mini": mini.name, "archivo_proc": proc.name}


def incorporar(datos: bytes, clave: str, descripcion: str, nombre_archivo: str,
               procedencia: str, url_origen: str | None = None,
               licencia: str | None = None, aprobada: bool = False) -> dict:
    """Guarda la fotografía y la asocia a una clave. Duplicado por hash:
    no crea una segunda foto; crea (o reutiliza) la asociación."""
    info = seguridad.validar_imagen(datos)
    clave = clave.strip()
    archivos = guardar_archivos(datos, info)
    conn = conectar()
    ahora = _ahora()
    with LOCK:
        with conn:
            fila = conn.execute(
                "SELECT id FROM fotos WHERE sha256=?", (archivos["sha256"],)).fetchone()
            if fila:
                foto_id = fila["id"]
            else:
                foto_id = _nuevo_id()
                conn.execute(
                    "INSERT INTO fotos (id,sha256,formato,ancho,alto,bytes,archivo,"
                    "archivo_mini,archivo_proc,procedencia,url_origen,licencia,"
                    "incorporada,aprobada,fecha_aprobacion)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (foto_id, archivos["sha256"], info.formato, info.ancho, info.alto,
                     len(datos), archivos["archivo"], archivos["archivo_mini"],
                     archivos["archivo_proc"], procedencia, url_origen, licencia,
                     ahora, 1 if aprobada else 0, ahora if aprobada else None))
            ya = conn.execute(
                "SELECT id,aprobada FROM asociaciones WHERE foto_id=? AND clave=?",
                (foto_id, clave)).fetchone()
            if ya:
                asoc_id = ya["id"]
                # reutilización de la misma foto en otra clave: si ya estaba
                # aprobada en algún producto, la nueva asociación entra aprobada
                if not ya["aprobada"]:
                    conn.execute(
                        "UPDATE asociaciones SET aprobada=1,fecha_aprobacion=? "
                        "WHERE id=? AND EXISTS(SELECT 1 FROM fotos WHERE id=? AND aprobada=1)",
                        (ahora, asoc_id, foto_id))
            else:
                asoc_id = _nuevo_id()
                conn.execute(
                    "INSERT INTO asociaciones (id,foto_id,clave,descripcion,"
                    "nombre_archivo,principal,revisar,creada,aprobada,fecha_aprobacion)"
                    " VALUES (?,?,?,?,?,0,0,?,?,?)",
                    (asoc_id, foto_id, clave, descripcion[:500],
                     nombre_archivo[:255], ahora, 1 if aprobada else 0,
                     ahora if aprobada else None))
                # si el producto ya tiene una principal aprobada, la nueva
                # asociación entra ya aprobada (decisión de Vero ya dada)
                previa = conn.execute(
                    "SELECT aprobada FROM asociaciones WHERE clave=? AND principal=1",
                    (clave,)).fetchone()
                if previa and previa["aprobada"] and not aprobada:
                    conn.execute(
                        "UPDATE asociaciones SET aprobada=1,fecha_aprobacion=? "
                        "WHERE id=?", (ahora, asoc_id))
                # primera fotografía del producto se vuelve principal
                cuenta = conn.execute(
                    "SELECT COUNT(*) FROM asociaciones WHERE clave=?", (clave,)).fetchone()[0]
                if cuenta == 1:
                    conn.execute(
                        "UPDATE asociaciones SET principal=1 WHERE id=?", (asoc_id,))
    return foto(foto_id, clave)


def foto(foto_id: str, clave: str | None = None) -> dict:
    conn = conectar()
    f = conn.execute("SELECT * FROM fotos WHERE id=?", (foto_id,)).fetchone()
    if not f:
        raise KeyError("La fotografía no existe.")
    datos = dict(f)
    datos["aprobada"] = bool(datos["aprobada"])
    if clave:
        a = conn.execute(
            "SELECT * FROM asociaciones WHERE foto_id=? AND clave=?",
            (foto_id, clave)).fetchone()
        if a:
            datos.update({
                "asociacion": dict(a),
                "principal": bool(a["principal"]),
                "revisar": bool(a["revisar"]),
                "asociacion_aprobada": bool(a["aprobada"]),
            })
    return datos


def _fila_a_dict(a) -> dict:
    d = dict(a)
    d["principal"] = bool(d["principal"])
    d["revisar"] = bool(d["revisar"])
    d["aprobada"] = bool(d["aprobada"])
    return d


def buscar(clave: str = "", descripcion: str = "", filtro: str = "todas") -> list[dict]:
    """Búsqueda por clave y descripción con filtros."""
    conn = conectar()
    clave = clave.strip()
    where, params = [], []
    if clave:
        where.append("(a.clave LIKE ? OR a.clave LIKE ?)")
        limpio = clave.replace(" ", "")
        params += ["%" + clave + "%", "%" + limpio + "%"]
    if descripcion:
        where.append("a.descripcion LIKE ?")
        params.append("%" + descripcion + "%")
    if filtro == "pendientes":
        where.append("a.aprobada=0")
    elif filtro == "aprobadas":
        where.append("a.aprobada=1")
    sql = ("SELECT a.*, f.formato,f.ancho,f.alto,f.bytes,f.procedencia,"
           "f.url_origen,f.licencia,f.incorporada "
           "FROM asociaciones a JOIN fotos f ON f.id=a.foto_id")
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY a.principal DESC, a.creada DESC"
    filas = conn.execute(sql, params).fetchall()
    resultados = []
    for a in filas:
        d = _fila_a_dict(a)
        if filtro in ("con_foto", "sin_foto") and not clave:
            pass  # filtros de cobertura se calculan en indicadores
        resultados.append(d)
    return resultados


def principales(claves: list[str]) -> dict[str, dict]:
    """Fotografía principal aprobada por clave (para la bandeja)."""
    conn = conectar()
    salida: dict[str, dict] = {}
    for clave in claves:
        a = conn.execute(
            "SELECT a.*, f.formato FROM asociaciones a JOIN fotos f ON f.id=a.foto_id "
            "WHERE a.clave=? AND a.principal=1 AND a.aprobada=1", (clave,)).fetchone()
        if a:
            salida[clave] = _fila_a_dict(a)
    return salida


def aprobar(foto_id: str, clave: str) -> dict:
    conn = conectar()
    ahora = _ahora()
    with LOCK:
        with conn:
            conn.execute(
                "UPDATE fotos SET aprobada=1,fecha_aprobacion=? WHERE id=?",
                (ahora, foto_id))
            conn.execute(
                "UPDATE asociaciones SET aprobada=1,fecha_aprobacion=? "
                "WHERE foto_id=? AND clave=?", (ahora, foto_id, clave))
    return foto(foto_id, clave)


def reemplazar(foto_id: str, clave: str, datos: bytes, descripcion: str,
               nombre_archivo: str, procedencia: str,
               url_origen: str | None = None, licencia: str | None = None) -> dict:
    """Reemplaza la asociación de una fotografía por una nueva (la vieja se
    desasocia; si era principal, la nueva hereda la principalía)."""
    vieja = conectar().execute(
        "SELECT principal FROM asociaciones WHERE foto_id=? AND clave=?",
        (foto_id, clave)).fetchone()
    era_principal = bool(vieja and vieja["principal"])
    desasociar(foto_id, clave)
    nueva = incorporar(datos, clave, descripcion, nombre_archivo, procedencia,
                       url_origen, licencia, aprobada=True)
    if era_principal:
        principal(foto_id=nueva["id"], clave=clave, forzar=True)
    return nueva


def principal(foto_id: str, clave: str, forzar: bool = False) -> dict:
    """Marca una fotografía como principal (una sola por clave)."""
    conn = conectar()
    with LOCK:
        with conn:
            existe = conn.execute(
                "SELECT id FROM asociaciones WHERE foto_id=? AND clave=?",
                (foto_id, clave)).fetchone()
            if not existe:
                raise KeyError("La fotografía no está asociada a esa clave.")
            if not forzar:
                aprobada = conn.execute(
                    "SELECT aprobada FROM asociaciones WHERE foto_id=? AND clave=?",
                    (foto_id, clave)).fetchone()[0]
                if not aprobada:
                    raise ValueError("Solo una fotografía aprobada puede ser principal.")
            conn.execute("UPDATE asociaciones SET principal=0 WHERE clave=?", (clave,))
            conn.execute(
                "UPDATE asociaciones SET principal=1 WHERE foto_id=? AND clave=?",
                (foto_id, clave))
    return foto(foto_id, clave)


def desasociar(foto_id: str, clave: str) -> None:
    """Quita la asociación. No borra físicamente la foto si otra clave
    sigue asociada; si no queda ninguna asociación, el archivo permanece
    (las fotos nunca se eliminan físicamente en esta etapa)."""
    conn = conectar()
    with LOCK:
        with conn:
            conn.execute(
                "DELETE FROM asociaciones WHERE foto_id=? AND clave=?",
                (foto_id, clave))
            # si la principal se fue, la más reciente aprobada toma su lugar
            resto = conn.execute(
                "SELECT a.foto_id FROM asociaciones a WHERE a.clave=? "
                "ORDER BY a.aprobada DESC, a.creada DESC LIMIT 1", (clave,)).fetchone()
            if resto:
                conn.execute(
                    "UPDATE asociaciones SET principal=1 WHERE foto_id=? AND clave=?",
                    (resto["foto_id"], clave))


def marcar_revision_si_cambio(clave: str, descripcion: str) -> bool:
    """Si la descripción del producto cambió respecto a la asociación,
    marca revisar=1 en sus asociaciones."""
    conn = conectar()
    filas = conn.execute(
        "SELECT id,descripcion FROM asociaciones WHERE clave=?", (clave,)).fetchall()
    if not filas:
        return False
    cambio = any((f["descripcion"] or "").strip() != descripcion.strip() for f in filas)
    if cambio:
        with LOCK:
            with conn:
                conn.execute(
                    "UPDATE asociaciones SET revisar=1 WHERE clave=?", (clave,))
    return cambio


def indicadores(claves_catalogo: list[str]) -> dict:
    """Cobertura sobre el catálogo cargado en la bandeja (no sobre toda la
    empresa): total, con/aprobada, sin y porcentaje."""
    conn = conectar()
    total = len(claves_catalogo)
    aprobadas = 0
    con_foto = 0
    for clave in claves_catalogo:
        a = conn.execute(
            "SELECT aprobada FROM asociaciones WHERE clave=? ORDER BY aprobada DESC LIMIT 1",
            (clave,)).fetchone()
        if a:
            con_foto += 1
            if a["aprobada"]:
                aprobadas += 1
    return {
        "total_catalogo": total,
        "con_foto": con_foto,
        "aprobadas": aprobadas,
        "sin_foto": total - con_foto,
        "cobertura": round(aprobadas / total * 100, 1) if total else 0.0,
    }


def ruta_relativa(archivo: str, tipo: str) -> Path:
    """Resuelve el archivo interno dentro de su carpeta. Solo se aceptan
    nombres generados internamente: nunca rutas del cliente."""
    base = {"orig": ruta_originales(), "mini": ruta_miniaturas(),
            "proc": ruta_procesadas()}[tipo]
    destino = (base / archivo)
    if destino.parent != base or "/" in archivo or "\\" in archivo or ".." in archivo:
        raise ValueError("Nombre de archivo interno inválido.")
    return destino
