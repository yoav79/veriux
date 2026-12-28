"""Entrega temporal. Solo el servidor de archivos escucha en la interfaz privada."""
import base64
import io
import ipaddress
import os
import secrets
import socket
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from PIL import Image

router = APIRouter()
DURACION = 600
LIMITE = 90 * 1024 * 1024
REDES = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
cerrojo = threading.Lock()
vigente = None


def privada(ip):
    return any(ipaddress.ip_address(ip) in red for red in REDES)


def interfaz():
    ip = os.getenv("VERIUX_IP_LOCAL")
    if not ip:
        # Consultar la ruta de salida sin enviar datos.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            ip = s.getsockname()[0]
    if not privada(ip):
        raise ValueError
    return ip


def preparar(datos):
    # Cuerpo: una a diez imágenes, cada una precedida por su longitud uint32 BE.
    entrada = io.BytesIO(datos)
    archivos = {}
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_STORED) as z:
        while entrada.tell() < len(datos):
            n = int.from_bytes(entrada.read(4), "big")
            if not 0 < n <= 12 * 1024 * 1024 or len(archivos) >= 10:
                raise ValueError
            png = entrada.read(n)
            if len(png) != n:
                raise ValueError
            with Image.open(io.BytesIO(png), formats=["PNG"]) as im:
                if im.size != (1080, 1920):
                    raise ValueError
                im.verify()
            nombre = f"Veriux-{len(archivos)+1:02}.png"
            archivos[nombre] = png
            z.writestr(nombre, png)
    if not archivos:
        raise ValueError
    fotos = ''.join(f'<article><img src="{k}" alt="{k}"><a href="{k}?guardar" download>Guardar {k[7:9]}</a></article>'
                    for k in archivos)
    pagina = f"""<!doctype html><html lang="es"><meta charset=utf-8>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Veriux · Tus publicaciones</title>
<style>body{{font:16px system-ui;background:#f7f5fa;color:#321942;margin:20px auto;padding:0 14px;max-width:760px}}
main{{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}}img{{width:100%;border-radius:12px}}
a{{background:#642994;color:white;display:block;text-align:center;padding:12px;border-radius:10px;text-decoration:none}}</style>
<h1>Veriux · {len(archivos)} publicaciones</h1>
<a href="Veriux.zip" download>Descargar todas en ZIP</a>
<p>Para guardar una en Fotos, mantén presionada la imagen y elige guardar.</p>
<main>{fotos}</main></html>"""
    archivos["Veriux.zip"] = salida.getvalue()
    archivos[""] = pagina.encode("utf-8")
    return archivos


class Descargas(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # No registrar el secreto del enlace.

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def do_GET(self):
        s = self.server
        ruta, _, opcion = self.path.partition("?")
        if (not privada(self.client_address[0]) or time.monotonic() >= s.fin
                or self.headers.get("Host") != s.host or not ruta.startswith(s.prefijo)):
            return self.send_error(404)
        nombre = ruta[len(s.prefijo):]
        datos = s.archivos.get(nombre)
        if datos is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", ("application/zip" if nombre.endswith(".zip")
                         else "image/png" if nombre else "text/html; charset=utf-8"))
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        if nombre and (opcion == "guardar" or nombre.endswith(".zip")):
            self.send_header("Content-Disposition", f'attachment; filename="{nombre}"')
        self.end_headers()
        self.wfile.write(datos)


def cerrar(servidor):
    global vigente
    if servidor is not None and servidor is vigente:
        vigente = None
        servidor.fin = 0
        servidor.archivos = {}
        servidor.shutdown()
        servidor.server_close()
        servidor.timer.cancel()


def caducar(servidor):
    with cerrojo:
        cerrar(servidor)


def abrir(archivos):
    global vigente
    import qrcode
    ip = interfaz()
    with cerrojo:
        s = ThreadingHTTPServer((ip, 0), Descargas)
        try:
            s.host = f"{ip}:{s.server_port}"
            s.prefijo = "/" + secrets.token_urlsafe(24) + "/"
            url = "http://" + s.host + s.prefijo
            buf = io.BytesIO()
            qrcode.make(url).save(buf, format="PNG")
            s.archivos = archivos
            s.fin = time.monotonic() + DURACION
            s.timer = threading.Timer(DURACION, caducar, args=(s,))
            s.timer.daemon = True
            cerrar(vigente)
            threading.Thread(target=s.serve_forever, args=(0.1,), daemon=True).start()
            vigente = s
            s.timer.start()
        except Exception:
            s.server_close()
            raise
    return dict(url=url, segundos=DURACION, qr=base64.b64encode(buf.getvalue()).decode())


@router.post("/api/entrega")
async def crear(request: Request):
    if request.headers.get("x-veriux") != "entrega":
        return JSONResponse({"error": "Solicitud no permitida."}, 403)
    datos = bytearray()
    async for trozo in request.stream():
        if len(datos) + len(trozo) > LIMITE:
            return JSONResponse({"error": "La tanda supera 90 MB. Descarga el ZIP."}, 413)
        datos.extend(trozo)
    try:
        archivos = preparar(datos)
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        return JSONResponse({"error": "Las imágenes deben ser PNG de 1080 × 1920."}, 400)
    try:
        return JSONResponse(abrir(archivos), headers={"Cache-Control": "no-store"})
    except ImportError:
        return JSONResponse({"error": "Instala qrcode con las dependencias de Veriux."}, 503)
    except (OSError, ValueError):
        return JSONResponse({"error": "Conéctate a una red privada o configura VERIUX_IP_LOCAL. También puedes descargar el ZIP."}, 503)


@router.post("/api/entrega/cerrar")
async def revocar(request: Request):
    if request.headers.get("x-veriux") != "entrega":
        return JSONResponse({"error": "Solicitud no permitida."}, 403)
    with cerrojo:
        cerrar(vigente)
    return {"ok": True}
