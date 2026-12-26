"""Normalización de consultas de búsqueda.

La consulta se construye a partir de la descripción original del catálogo.
El diccionario de abreviaturas es editable (diccionario_consultas.json) y
solo se usa para expandir texto: nunca modifica el catálogo.

No se envía a los buscadores nada más que la descripción del producto:
ni costos, ni precios, ni existencias, ni archivos de Excel.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA_DICCIONARIO = RAIZ / "diccionario_consultas.json"

DICCIONARIO_POR_DEFECTO = {
    "T/CARTA": "tamaño carta",
    "T/OFICIO": "tamaño oficio",
    "C/20": "paquete de 20",
    "C/10": "paquete de 10",
    "C/100": "paquete de 100",
    "C/50": "paquete de 50",
    "PZAS": "piezas",
    "PZA": "pieza",
    "D/": "de",
    "PZA/": "pieza",
}

# Palabras que no describen el producto y se omiten en la consulta corta.
VACIAS = {
    "JUEGOS", "JUEGO", "PIEZAS", "PIEZA", "UNIDAD", "UNIDADES", "PAQUETE",
    "DE", "DEL", "LA", "EL", "LOS", "LAS", "CON", "PARA", "Y", "EN", "EN",
}

COLORES = {
    "NEGRO", "NEGRA", "ROJO", "ROJA", "ROSA", "ROSADO", "AZUL", "AZULES",
    "AMARILLO", "AMARILLA", "NARANJA", "VERDE", "TRANSPARENTE", "BLANCO",
    "BLANCA", "GRIS", "MARRON", "MORADO", "MORADA", "LILA", "BEIGE", "VINO",
    "TURQUESA", "CAFÉ", "CAFE", "MULTICOLOR", "PLATEADO", "DORADO", "SUR",
}


def _cargar_diccionario() -> dict[str, str]:
    diccionario = dict(DICCIONARIO_POR_DEFECTO)
    if RUTA_DICCIONARIO.exists():
        try:
            usuario = json.loads(RUTA_DICCIONARIO.read_text(encoding="utf-8"))
            if isinstance(usuario, dict):
                for clave, valor in usuario.items():
                    if isinstance(clave, str) and isinstance(valor, str):
                        diccionario[clave] = valor
        except (json.JSONDecodeError, OSError):
            pass
    return diccionario


def guardar_diccionario(diccionario: dict) -> dict:
    limpio = {str(k): str(v) for k, v in diccionario.items()
              if isinstance(k, str) and isinstance(v, str) and k.strip()}
    RUTA_DICCIONARIO.write_text(
        json.dumps(limpio, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    return limpio


def _segmentos(descripcion: str, diccionario: dict) -> list[tuple[str, bool]]:
    """Divide la descripción en segmentos: (texto, es_expansion)."""
    texto = descripcion.upper()
    piezas = []
    pendientes = dict(diccionario)
    while texto:
        encontrado = None
        for clave in sorted(pendientes, key=len, reverse=True):
            if clave.upper() in texto:
                encontrado = clave
                break
        if not encontrado:
            piezas.append((texto, False))
            break
        antes, _, despues = texto.partition(encontrado.upper())
        if antes.strip():
            piezas.append((antes, False))
        piezas.append((pendientes.pop(encontrado), True))
        texto = despues
    return piezas


def _tokens(texto: str) -> list[str]:
    return [t for t in re.split(r"[\s/()\[\],;.:+]+", texto) if t]


def construir_consulta(descripcion: str, diccionario: dict | None = None) -> dict:
    """Devuelve la consulta normalizada y sus alternativas a partir de la descripción."""
    diccionario = diccionario or _cargar_diccionario()
    segmentos = _segmentos(descripcion, diccionario)

    marca = ""
    modelo: list[str] = []
    color = ""
    otros: list[str] = []
    expansiones: list[str] = []

    for texto, es_expansion in segmentos:
        if es_expansion:
            expansiones.append(texto)
            continue
        for token in _tokens(texto):
            if token.upper() in COLORES and not color:
                color = token
                continue
            if not marca:
                marca = token
            elif not expansiones:
                modelo.append(token)
            else:
                otros.append(token)

    completa = " ".join(
        [marca] + modelo + expansiones + [t for t in otros if t.upper() not in VACIAS]
        + ([color] if color else [])
    ).strip()
    corta = " ".join([marca] + modelo + ([color] if color else [])).strip()

    return {
        "original": descripcion,
        "consulta": completa or descripcion,
        "alternativa": corta or descripcion,
        "marca": marca,
        "modelo": " ".join(modelo),
        "color": color,
        "presentacion": " ".join(expansiones),
    }
