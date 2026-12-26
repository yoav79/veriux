"""Medición de efectividad del buscador con productos reales del catálogo.

Usa el servicio local y la API oficial de Wikimedia Commons. No inventa
coincidencias: la clasificación es mecánica (el título o la descripción del
resultado debe contener los tokens de marca, modelo y color).

Uso:
    python medir_lote.py --url http://127.0.0.1:8765 --n 10
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent
VACIAS = {"DE", "DEL", "LA", "EL", "LOS", "LAS", "Y", "EN", "CON", "PARA",
          "PAQUETE", "JUEGO", "JUEGOS", "PIEZAS", "PIEZA"}


# Categoría comercial aproximada de cada línea del catálogo. Sirve solo para
# medir qué encuentra un buscador de archivos libres cuando la consulta es
# genérica; no describe el producto concreto ni se usa en la aplicación.
CATEGORIA = {
    "PASTA": "folder",
    "MARCATEXTO": "highlighter marker",
    "MARC PIZARRON": "whiteboard marker",
    "BOL": "ballpoint pen",
    "REPUESTO CUTTER": "utility knife blade",
}


def categoria(descripcion: str) -> str:
    for clave, valor in CATEGORIA.items():
        if descripcion.startswith(clave):
            return valor
    return ""


def leer_catalogo() -> list[tuple[str, str]]:
    texto = (RAIZ / "productos.js").read_text(encoding="utf-8")
    pares = re.findall(r'\[\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\]', texto)
    return [(a, b) for a, b in pares]


def normalizar(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in base if not unicodedata.combining(c))


def tokens_significativos(consulta: str) -> list[str]:
    limpio = re.sub(r"[^\w\s/]+", " ", normalizar(consulta))
    salida = []
    for token in limpio.split():
        if token in VACIAS or len(token) < 2:
            continue
        salida.append(token)
    return salida


def medir_generico(base: str, cuantos: int = 10, limite: int = 12) -> dict:
    """Mide el mismo lote con una consulta por categoría (más corta)."""
    catalogo = leer_catalogo()[:cuantos]
    informe = {
        "consultados": 0, "con_resultados": 0, "coincidencia_exacta": 0,
        "resultados_aproximados": 0, "sin_resultados": 0, "con_error": 0,
        "tiempo_total_s": 0.0, "detalle": [],
    }
    inicio = time.time()
    with httpx.Client(timeout=60) as cliente:
        for clave, descripcion in catalogo:
            consulta = categoria(descripcion)
            if not consulta:
                continue
            datos = cliente.post(base + "/api/buscar", json={
                "clave": clave, "consulta": consulta, "limite": limite}).json()
            resultados = datos.get("resultados", [])
            informe["consultados"] += 1
            if resultados:
                informe["con_resultados"] += 1
                informe["resultados_aproximados"] += 1
            elif datos.get("errores"):
                informe["con_error"] += 1
            else:
                informe["sin_resultados"] += 1
            informe["detalle"].append({
                "clave": clave, "descripcion": descripcion, "consulta": consulta,
                "resultados": len(resultados),
                "ejemplos": [r.get("titulo", "")[:70] for r in resultados[:2]],
            })
    informe["tiempo_total_s"] = round(time.time() - inicio, 2)
    return informe


def medir(base: str, cuantos: int = 10, limite: int = 12) -> dict:
    catalogo = leer_catalogo()[:cuantos]
    informe = {
        "consultados": 0,
        "con_resultados": 0,
        "coincidencia_exacta": 0,
        "resultados_aproximados": 0,
        "sin_resultados": 0,
        "con_error": 0,
        "tiempo_total_s": 0.0,
        "detalle": [],
    }
    inicio = time.time()
    with httpx.Client(timeout=60) as cliente:
        norm = cliente.post(base + "/api/consultas", json={
            "productos": [[c, d] for c, d in catalogo]}).json()
        consultas = {c["clave"]: c for c in norm.get("consultas", [])}
        for clave, descripcion in catalogo:
            info = consultas.get(clave, {})
            completa = info.get("consulta", descripcion)
            alternativa = info.get("alternativa", descripcion)
            tokens = tokens_significativos(alternativa)
            datos = cliente.post(base + "/api/buscar", json={
                "clave": clave, "consulta": completa, "limite": limite}).json()
            resultados = datos.get("resultados", [])
            errores = datos.get("errores", [])
            exactos, aproximados = 0, 0
            for r in resultados:
                texto = normalizar(" ".join([r.get("titulo", ""),
                                             r.get("descripcion", "")]))
                tiene = [t for t in tokens if t in texto]
                if tokens and all(t in texto for t in tokens):                    exactos += 1
                elif tiene:
                    aproximados += 1
            informe["consultados"] += 1
            if resultados:
                informe["con_resultados"] += 1
            elif errores:
                informe["con_error"] += 1
            else:
                informe["sin_resultados"] += 1
            if exactos:
                informe["coincidencia_exacta"] += 1
            elif aproximados:
                informe["resultados_aproximados"] += 1
            informe["detalle"].append({
                "clave": clave,
                "descripcion": descripcion,
                "consulta": completa,
                "alternativa": alternativa,
                "resultados": len(resultados),
                "exactos": exactos,
                "aproximados": aproximados,
                "errores": [e.get("mensaje", "") for e in errores],
                "ejemplos": [r.get("titulo", "")[:70] for r in resultados[:2]],
            })
    informe["tiempo_total_s"] = round(time.time() - inicio, 2)
    return informe


def texto_informe(informe: dict) -> str:
    lineas = [
        "Productos consultados: %d" % informe["consultados"],
        "Productos con resultados: %d" % informe["con_resultados"],
        "Coincidencia exacta verificable: %d" % informe["coincidencia_exacta"],
        "Resultados aproximados: %d" % informe["resultados_aproximados"],
        "Sin resultados: %d" % informe["sin_resultados"],
        "Con error del buscador: %d" % informe["con_error"],
        "Tiempo total de búsqueda: %.2f s" % informe["tiempo_total_s"],
    ]
    for d in informe["detalle"]:
        lineas.append("  %-8s %-42s resultados=%-3d exactos=%d aprox=%d %s" % (
            d["clave"], d["descripcion"][:42], d["resultados"], d["exactos"],
            d["aproximados"], ("errores: " + "; ".join(d["errores"])) if d["errores"] else ""))
    return "\n".join(lineas)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8765")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    informe = medir(args.url, args.n)
    generico = medir_generico(args.url, args.n)
    if args.json:
        print(json.dumps({"catalogo": informe, "generico": generico},
                         ensure_ascii=False, indent=2))
    else:
        print(texto_informe(informe))
        print("")
        print("--- con consulta genérica por categoría ---")
        print(texto_informe(generico))
    sys.exit(0)
