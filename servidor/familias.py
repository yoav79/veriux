"""Definiciones locales. Sin precios, imágenes ni aprobaciones comerciales."""
import json
import sqlite3
from contextlib import closing

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .biblioteca import directorio_datos

router = APIRouter()


class Variante(BaseModel):
    clave: str = Field(min_length=1, max_length=120)
    etiqueta: str = Field(max_length=50)
    grupo: str = Field(max_length=35)
    descripcion: str = Field(max_length=500)


class Familia(BaseModel):
    nombre: str = Field(min_length=1, max_length=90)
    unidad: str = Field(min_length=1, max_length=65)
    variantes: list[Variante] = Field(min_length=2)


def conectar():
    ruta = directorio_datos()
    ruta.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(ruta / "familias.db")
    db.execute("CREATE TABLE IF NOT EXISTS familias (nombre TEXT PRIMARY KEY, datos TEXT NOT NULL)")
    return db


@router.get("/api/familias")
def todas():
    with closing(conectar()) as db:
        return [json.loads(r[0]) for r in db.execute("SELECT datos FROM familias ORDER BY nombre")]


@router.put("/api/familias")
def guardar(f: Familia, request: Request):
    if request.headers.get('x-veriux') != 'familias':
        return JSONResponse({'error': 'Origen no autorizado.'}, 403)
    claves = {v.clave.strip() for v in f.variantes}
    if (not f.nombre.strip() or not f.unidad.strip() or not all(claves)
            or len(claves) != len(f.variantes) or any(not v.etiqueta.strip() for v in f.variantes)):
        return JSONResponse({'error': 'Revisa nombre, unidad, claves y variantes.'}, 400)
    datos = f.model_dump() if hasattr(f, 'model_dump') else f.dict()
    with closing(conectar()) as db, db:
        db.execute("INSERT OR REPLACE INTO familias VALUES (?, ?)",
                   (f.nombre.strip().casefold(), json.dumps(datos, ensure_ascii=False)))
    return {'ok': True}
