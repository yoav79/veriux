"""Importación local de una instantánea del ERP."""
import csv
import io
import json
import os
import tempfile
from decimal import Decimal, InvalidOperation
from zipfile import ZipFile

from openpyxl import load_workbook
from .biblioteca import directorio_datos

REQUERIDOS = ("Clave", "Descripcion", "ExistenciaDisponible", "PrecioVenta", "Categoria")
MAX_BYTES = 16 * 1024 * 1024


def ruta():
    return directorio_datos() / "catalogo-erp.json"


def filas(datos, formato):
    if formato == "csv":
        yield from csv.reader(io.StringIO(datos.decode("utf-8-sig"), newline=""), strict=True)
        return
    if formato != "xlsx":
        raise ValueError("Elige un .xlsx o un .csv UTF-8.")
    with ZipFile(io.BytesIO(datos)) as archivo:
        if sum(f.file_size for f in archivo.infolist()) > 96 * 1024 * 1024:
            raise ValueError("El libro supera el tamaño permitido.")
    libro = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    try:
        if "Productos" not in libro.sheetnames:
            raise ValueError("Falta la hoja Productos.")
        hoja = libro["Productos"]
        if (hoja.max_column or 0) > 256:
            raise ValueError("La hoja supera 256 columnas.")
        yield from hoja.values
    finally:
        libro.close()


def numero(valor):
    try:
        n = Decimal(str(valor))
        if n.is_finite() and 0 <= n <= 999999999999:
            return n
    except InvalidOperation:
        pass
    raise ValueError("Usa un número válido mayor o igual a cero.")


def leer(datos, formato):
    registros = filas(datos, formato)
    encabezado = [str(x or "").strip() for x in next(registros, ())]
    faltan = set(REQUERIDOS) - set(encabezado)
    if faltan:
        raise ValueError("Faltan columnas: " + ", ".join(sorted(faltan)))
    if len(set(filter(None, encabezado))) != len(list(filter(None, encabezado))):
        raise ValueError("Hay encabezados duplicados.")
    productos, vistas = [], set()
    total = 0
    for indice, valores in enumerate(registros, 2):
        if indice > 100001:
            raise ValueError("El archivo supera 100 000 filas.")
        if not any(x is not None and x != "" for x in valores):
            continue
        campos = dict(zip(encabezado, valores))
        def texto(nombre):
            valor = campos.get(nombre)
            return "" if valor is None else str(valor).strip()
        try:
            clave = texto("Clave")
            if not isinstance(campos.get("Clave"), str) or not clave or clave in vistas:
                raise ValueError("La clave debe ser texto, única y no vacía.")
            vistas.add(clave)
            nombre, categoria = texto("Descripcion"), texto("Categoria")
            if not nombre or not categoria:
                raise ValueError("Completa Descripcion y Categoria.")
            existencia = numero(texto("ExistenciaDisponible"))
            if existencia != existencia.to_integral_value():
                raise ValueError("La existencia debe ser entera.")
            precio = numero(texto("PrecioVenta") or "0")
            if precio != precio.quantize(Decimal(".01")):
                raise ValueError("El precio admite hasta dos decimales.")
            activo = texto("Activo").lower()
            if activo not in ("", "si", "sí", "no"):
                raise ValueError("Activo admite Sí o No.")
            total += 1
            if activo != "no":
                productos.append(dict(clave=clave,nombre=nombre,categoria=categoria, existencia=int(existencia),
                    precio=format(precio,".2f") if precio else "", unidad=texto("UnidadVenta"),
                    familia=texto("Familia"), variante=texto("Variante")))
        except ValueError as error:
            raise ValueError(f"Fila {indice}: {error}") from error
    if not total:
        raise ValueError("El archivo no contiene productos.")
    return productos, total


def guardar(productos):
    destino = ruta()
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=destino.parent, delete=False) as f:
        temporal = f.name
        try:
            json.dump(productos, f, ensure_ascii=False)
            f.close()
            os.replace(temporal, destino)
        finally:
            if os.path.exists(temporal):
                os.unlink(temporal)
