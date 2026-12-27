"""Sesión persistente de búsqueda de fotografías (U02C.1-R01B.1).

El servicio local (FastAPI) es la autoridad del estado del lote; SQLite
conserva el progreso para recuperarlo tras reiniciar. La extensión de
Chrome es un cliente del servicio, no dueña del estado.

Vive en la MISMA base de datos que la biblioteca (veriux.db) para que una
captura y su progreso se guarden de forma coherente. Nunca guarda precios
ni costos.

Tablas (nombres adaptados al estilo de biblioteca.py):
  lotes            -> un lote de búsqueda (estado y marcas de tiempo)
  lote_productos   -> productos del lote, en el orden original de la bandeja
  lote_operaciones -> operaciones de captura (idempotencia)

Estados del lote:    READY, ACTIVE, PAUSED, COMPLETED, CANCELLED
Estados de producto: PENDING, SEARCHING, CAPTURED, REUSED, SKIPPED
"""
from __future__ import annotations

import hashlib
import threading
import time
import uuid

from . import biblioteca

MAX_PRODUCTOS = 10
ESTADOS_LOTE = ("READY", "ACTIVE", "PAUSED", "COMPLETED", "CANCELLED")
ESTADOS_PRODUCTO = ("PENDING", "SEARCHING", "CAPTURED", "REUSED", "SKIPPED")
FINALIZADOS = ("COMPLETED", "CANCELLED")
SIN_BUSQUEDA = ("PENDING", "SEARCHING")
CERRADOS = ("CAPTURED", "REUSED", "SKIPPED")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS lotes (
  id TEXT PRIMARY KEY,
  estado TEXT NOT NULL,
  creado TEXT NOT NULL,
  actualizado TEXT NOT NULL,
  terminado TEXT
);
CREATE TABLE IF NOT EXISTS lote_productos (
  id TEXT PRIMARY KEY,
  lote_id TEXT NOT NULL REFERENCES lotes(id),
  clave TEXT NOT NULL,
  descripcion TEXT NOT NULL,
  consulta TEXT NOT NULL,
  posicion INTEGER NOT NULL,
  estado TEXT NOT NULL,
  foto_id TEXT,
  actualizado TEXT NOT NULL,
  UNIQUE (lote_id, clave)
);
CREATE TABLE IF NOT EXISTS lote_operaciones (
  operacion TEXT NOT NULL,
  lote_id TEXT NOT NULL REFERENCES lotes(id),
  producto_id TEXT NOT NULL,
  clave TEXT NOT NULL,
  foto_id TEXT,
  contenido TEXT,
  creado TEXT NOT NULL,
  PRIMARY KEY (lote_id, operacion)
);
CREATE INDEX IF NOT EXISTS idx_lote_productos_lote
  ON lote_productos(lote_id, posicion);
"""

_preparado = False
_lock = threading.RLock()  # reentrante: crear() lo toma y _conn() también


class ErrorLote(Exception):
    """Error de regla de negocio. `codigo` es el HTTP sugerido."""

    def __init__(self, mensaje: str, codigo: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


# ------------------------------------------------------------------ util
def _ahora() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _nuevo_id() -> str:
    return uuid.uuid4().hex[:16]


def _conn():
    """Conexión compartida con la biblioteca; tablas del lote idempotentes."""
    global _preparado
    conn = biblioteca.conectar()
    if not _preparado:
        with _lock:
            if not _preparado:
                conn.executescript(ESQUEMA)
                conn.commit()
                _preparado = True
    return conn


def _fila_producto(fila) -> dict:
    d = dict(fila)
    d["producto_id"] = d["id"]
    d.pop("id", None)
    return d


def _productos(lote_id: str) -> list[dict]:
    filas = _conn().execute(
        "SELECT * FROM lote_productos WHERE lote_id=? ORDER BY posicion",
        (lote_id,)).fetchall()
    return [_fila_producto(f) for f in filas]


def _producto(lote_id: str, clave: str) -> dict:
    fila = _conn().execute(
        "SELECT * FROM lote_productos WHERE lote_id=? AND clave=?",
        (lote_id, clave)).fetchone()
    if not fila:
        raise ErrorLote("El producto no pertenece al lote.", 404)
    return _fila_producto(fila)


def _lote(lote_id: str) -> dict:
    fila = _conn().execute("SELECT * FROM lotes WHERE id=?", (lote_id,)).fetchone()
    if not fila:
        raise ErrorLote("El lote no existe.", 404)
    return dict(fila)


def _vigente_id() -> str | None:
    fila = _conn().execute(
        "SELECT id FROM lotes WHERE estado NOT IN (?,?) ORDER BY creado DESC LIMIT 1",
        FINALIZADOS).fetchone()
    return fila["id"] if fila else None


def _tocar(lote_id: str, estado: str | None = None,
           terminado: bool = False) -> None:
    conn = _conn()
    if estado:
        conn.execute("UPDATE lotes SET estado=?, actualizado=? WHERE id=?",
                     (estado, _ahora(), lote_id))
    else:
        conn.execute("UPDATE lotes SET actualizado=? WHERE id=?", (_ahora(), lote_id))
    if terminado:
        conn.execute("UPDATE lotes SET terminado=? WHERE id=?", (_ahora(), lote_id))
    conn.commit()


def _completar_si_no_queda(lote_id: str) -> bool:
    """Cierra el lote cuando no queda ningún producto por buscar."""
    pendientes = _conn().execute(
        "SELECT COUNT(*) FROM lote_productos WHERE lote_id=? AND estado IN (?,?)",
        (lote_id, "PENDING", "SEARCHING")).fetchone()[0]
    if pendientes:
        return False
    lote = _lote(lote_id)
    if lote["estado"] not in FINALIZADOS:
        _tocar(lote_id, "COMPLETED", terminado=True)
    return True


# --------------------------------------------------------------- lectura
def resumen(lote_id: str) -> dict:
    """Conteos de progreso del lote (sin datos de contacto ni precios)."""
    productos = _productos(lote_id)
    total = len(productos)
    conteo = {estado: 0 for estado in ESTADOS_PRODUCTO}
    for p in productos:
        conteo[p["estado"]] = conteo.get(p["estado"], 0) + 1
    cerrados = conteo["CAPTURED"] + conteo["REUSED"] + conteo["SKIPPED"]
    actual = None
    for p in productos:
        if p["estado"] == "SEARCHING":
            actual = p
            break
    if actual is None:
        for p in productos:
            if p["estado"] == "PENDING":
                actual = p
                break
    lote = _lote(lote_id)
    return {
        "lote_id": lote_id,
        "estado": lote["estado"],
        "total": total,
        "pendientes": conteo["PENDING"],
        "en_busqueda": conteo["SEARCHING"],
        "capturados": conteo["CAPTURED"],
        "reutilizados": conteo["REUSED"],
        "omitidos": conteo["SKIPPED"],
        "cerrados": cerrados,
        "producto_actual": actual,
        "porcentaje_avance": round(cerrados / total * 100, 1) if total else 0.0,
        "creado": lote["creado"],
        "actualizado": lote["actualizado"],
        "terminado": lote["terminado"],
    }


def obtener(lote_id: str) -> dict:
    """Lote completo: estado, productos en orden y resumen de progreso."""
    lote = _lote(lote_id)
    productos = _productos(lote_id)
    return {
        "lote_id": lote_id,
        "estado": lote["estado"],
        "creado": lote["creado"],
        "actualizado": lote["actualizado"],
        "terminado": lote["terminado"],
        "productos": productos,
        "resumen": resumen(lote_id),
    }


def vigente() -> dict | None:
    """Lote no finalizado (el único que puede existir por instalación)."""
    lote_id = _vigente_id()
    return obtener(lote_id) if lote_id else None


# --------------------------------------------------------------- escritura
def crear(productos: list) -> dict:
    """Crea el lote desde la interfaz local. Reglas: un solo lote no
    finalizado, máximo 10 productos, sin claves duplicadas, orden original.
    Sin precios ni costos: el lote solo guarda clave, descripción y
    consulta de búsqueda."""
    if not isinstance(productos, list) or not productos:
        raise ErrorLote("Lista de productos inválida.")
    if len(productos) > MAX_PRODUCTOS:
        raise ErrorLote("Máximo %d productos por lote." % MAX_PRODUCTOS)

    filas, claves = [], set()
    for posicion, crudo in enumerate(productos, start=1):
        if not isinstance(crudo, dict):
            raise ErrorLote("Producto inválido en la lista.")
        clave = str(crudo.get("clave") or "").strip()
        if not clave:
            raise ErrorLote("Falta la clave del producto.")
        if len(clave) > 120:
            raise ErrorLote("Clave de producto demasiado larga.")
        if clave in claves:
            raise ErrorLote("Claves duplicadas: %s." % clave)
        claves.add(clave)
        filas.append({
            "clave": clave,
            "descripcion": str(crudo.get("descripcion") or "")[:500],
            "consulta": str(crudo.get("consulta") or "")[:200],
            "posicion": posicion,
        })

    with _lock:
        if _vigente_id():
            raise ErrorLote("Ya hay un lote sin finalizar.", 409)
        conn = _conn()
        ahora = _ahora()
        lote_id = _nuevo_id()
        # los productos con fotografía principal aprobada se reutilizan
        principales = biblioteca.principales([f["clave"] for f in filas])
        with conn:
            conn.execute(
                "INSERT INTO lotes (id,estado,creado,actualizado,terminado)"
                " VALUES (?,?,?,?,NULL)", (lote_id, "READY", ahora, ahora))
            for f in filas:
                principal = principales.get(f["clave"])
                estado = "REUSED" if principal else "PENDING"
                conn.execute(
                    "INSERT INTO lote_productos (id,lote_id,clave,descripcion,"
                    "consulta,posicion,estado,foto_id,actualizado)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (_nuevo_id(), lote_id, f["clave"], f["descripcion"],
                     f["consulta"], f["posicion"], estado,
                     principal["foto_id"] if principal else None, ahora))
        # si todo se reutilizó no hay nada que buscar: el lote nace terminado
        _completar_si_no_queda(lote_id)
    return obtener(lote_id)


def iniciar(lote_id: str) -> dict:
    """READY -> ACTIVE. Si no queda nada por buscar, el lote se cierra."""
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] == "PAUSED":
        return continuar(lote_id)
    if lote["estado"] != "READY":
        raise ErrorLote("El lote ya está iniciado.", 409)
    if _completar_si_no_queda(lote_id):
        return obtener(lote_id)
    _tocar(lote_id, "ACTIVE")
    return obtener(lote_id)


def pausar(lote_id: str) -> dict:
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] != "ACTIVE":
        raise ErrorLote("El lote no está en curso.", 409)
    _tocar(lote_id, "PAUSED")
    return obtener(lote_id)


def continuar(lote_id: str) -> dict:
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] != "PAUSED":
        raise ErrorLote("El lote no está pausado.", 409)
    _tocar(lote_id, "ACTIVE")
    return obtener(lote_id)


def cancelar(lote_id: str) -> dict:
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    _tocar(lote_id, "CANCELLED", terminado=True)
    return obtener(lote_id)


def siguiente(lote_id: str) -> dict:
    """Producto pendiente que toca. Si ya hay uno en búsqueda se devuelve el
    mismo (doble clic no avanza dos posiciones) y nunca hay dos SEARCHING
    a la vez en el mismo lote."""
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] != "ACTIVE":
        raise ErrorLote("El lote no está en curso.", 409)
    productos = _productos(lote_id)
    for p in productos:
        if p["estado"] == "SEARCHING":
            return {"lote_id": lote_id, "producto": p, "completado": False,
                    "resumen": resumen(lote_id)}
    for p in productos:
        if p["estado"] == "PENDING":
            conn = _conn()
            with conn:
                conn.execute(
                    "UPDATE lote_productos SET estado='SEARCHING', actualizado=?"
                    " WHERE id=?", (_ahora(), p["producto_id"]))
            _tocar(lote_id)
            return {"lote_id": lote_id, "producto": _producto(lote_id, p["clave"]),
                    "completado": False, "resumen": resumen(lote_id)}
    _completar_si_no_queda(lote_id)
    return {"lote_id": lote_id, "producto": None, "completado": True,
            "resumen": resumen(lote_id)}


def modificar_consulta(lote_id: str, clave: str, consulta: str) -> dict:
    """Cambia la consulta de búsqueda de un producto del lote."""
    producto = _producto(lote_id, clave)
    if producto["estado"] in CERRADOS:
        raise ErrorLote("El producto ya está cerrado.", 409)
    consulta = str(consulta or "").strip()[:200]
    if not consulta:
        raise ErrorLote("Falta la consulta.")
    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE lote_productos SET consulta=?, actualizado=?"
            " WHERE id=?", (consulta, _ahora(), producto["producto_id"]))
    _tocar(lote_id)
    return _producto(lote_id, clave)


def omitir(lote_id: str, clave: str) -> dict:
    """Omite un producto pendiente (sigue buscado por Vero más adelante)."""
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] != "ACTIVE":
        raise ErrorLote("El lote no está en curso.", 409)
    producto = _producto(lote_id, clave)
    if producto["estado"] in CERRADOS:
        raise ErrorLote("El producto ya está cerrado.", 409)
    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE lote_productos SET estado='SKIPPED', actualizado=?"
            " WHERE id=?", (_ahora(), producto["producto_id"]))
    _tocar(lote_id)
    _completar_si_no_queda(lote_id)
    return obtener(lote_id)


def _operacion(lote_id: str, operacion: str):
    return _conn().execute(
        "SELECT * FROM lote_operaciones WHERE lote_id=? AND operacion=?",
        (lote_id, operacion)).fetchone()


def capturar(lote_id: str, clave: str, operacion: str, datos: bytes | None = None,
             foto_id: str | None = None, descripcion: str = "",
             nombre: str = "captura", url_origen: str | None = None) -> dict:
    """Registra la fotografía de un producto y lo marca CAPTURED.

    La captura entra PENDIENTE de aprobación comercial: CAPTURED no es
    fotografía aprobada. Idempotente por identificador de operación: la
    misma operación repetida no duplica efectos; repetida con contenido
    incompatible se rechaza. Si el guardado de la fotografía falla, el
    producto NO se marca CAPTURED."""
    if not operacion:
        raise ErrorLote("Falta el identificador de operación.")
    lote = _lote(lote_id)
    if lote["estado"] in FINALIZADOS:
        raise ErrorLote("El lote ya está finalizado.", 409)
    if lote["estado"] != "ACTIVE":
        raise ErrorLote("El lote no está en curso.", 409)
    producto = _producto(lote_id, clave)

    contenido = None
    if datos is not None:
        contenido = hashlib.sha256(datos).hexdigest()
    elif foto_id:
        contenido = "foto:%s" % foto_id

    previa = _operacion(lote_id, operacion)
    if previa:
        if previa["clave"] != clave:
            raise ErrorLote("Operación repetida con contenido incompatible.", 409)
        if previa["contenido"] and contenido and previa["contenido"] != contenido:
            raise ErrorLote("Operación repetida con contenido incompatible.", 409)
        # misma operación, mismo contenido: no se repite ningún efecto
        actual = _producto(lote_id, clave)
        return {"ok": True, "repetido": True, "lote_id": lote_id,
                "producto": actual, "foto_id": previa["foto_id"],
                "resumen": resumen(lote_id)}

    if producto["estado"] in CERRADOS:
        raise ErrorLote("El producto ya está cerrado.", 409)

    if datos is not None:
        registro = biblioteca.incorporar(
            datos, clave, descripcion or producto["descripcion"], nombre,
            "extension", url_origen, None, aprobada=False)
        foto_id = registro["id"]
    elif foto_id:
        try:
            registro = biblioteca.foto(foto_id, clave)
        except KeyError:
            raise ErrorLote("La fotografía no existe.", 404)
        if not registro.get("asociacion"):
            raise ErrorLote(
                "La fotografía no corresponde a la clave del producto.", 400)
    else:
        raise ErrorLote("Falta la fotografía capturada.")

    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE lote_productos SET estado='CAPTURED', foto_id=?, actualizado=?"
            " WHERE id=?", (foto_id, _ahora(), producto["producto_id"]))
        conn.execute(
            "INSERT INTO lote_operaciones (operacion,lote_id,producto_id,clave,"
            "foto_id,contenido,creado) VALUES (?,?,?,?,?,?,?)",
            (operacion, lote_id, producto["producto_id"], clave, foto_id,
             contenido, _ahora()))
    _tocar(lote_id)
    _completar_si_no_queda(lote_id)
    return {"ok": True, "repetido": False, "lote_id": lote_id,
            "producto": _producto(lote_id, clave), "foto_id": foto_id,
            "resumen": resumen(lote_id)}
