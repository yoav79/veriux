"""QA de la extensión de Chrome (U02C.1) · parte determinista, sin navegador.

Complementa `QA_U02C1.py` con las comprobaciones REUTILIZABLES de la
batería de navegador (bateria2.py): las que se pueden resolver por API,
sin Chrome real, sin perfil personal y sin contenido de Google.

Comprobado aquí (todo por HTTP contra el servicio local):
  - el origen `chrome-extension://` solo puede tocar las rutas de la
    extensión (`/api/ext/*`, `/api/imagen`, `/api/estado`);
  - el token de vinculación se lee en caliente y se revoca;
  - la fotografía guardada desde la extensión entra PENDIENTE y con
    procedencia `extension`;
  - no es principal hasta que Vero la aprueba en Veriux;
  - tras aprobarla, aparece como principal y la bandeja la marca con foto.

Las comprobaciones que necesitan Chrome real, un perfil o Google Imágenes
quedan FUERA de este archivo (pruebas externas/manuales): sesión iniciada
por el service worker, pestaña de Google abierta, popup visible, confirmación
en el popup, guardado desde el popup, cancelación de sesión y errores JS.

Uso:  .venv/bin/python QA_EXT_U02C1.py
Variables de entorno opcionales:
  VERIUX_QA_PORT   puerto del servicio de prueba (por defecto 8793)
"""
from __future__ import annotations

import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parent
PUERTO = int(os.environ.get('VERIUX_QA_PORT') or 8793)
ORIGEN_EXT = 'chrome-extension://ficheroextensionalparapruebas'

tmp = Path(tempfile.mkdtemp(prefix='veriux_qa_ext_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)  # datos aislados de esta ejecución
fallos = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    if not cond:
        fallos.append(nombre)


def png(w=700, h=500, color=(140, 30, 30)) -> bytes:
    b = io.BytesIO()
    Image.new('RGB', (w, h), color).save(b, 'PNG')
    return b.getvalue()


def api(metodo, ruta, cuerpo=None, cabeceras=None, datos=None):
    req = urllib.request.Request(
        'http://127.0.0.1:%d%s' % (PUERTO, ruta), method=metodo,
        data=(json.dumps(cuerpo).encode() if cuerpo is not None else datos) or b'')
    for k, v in (cabeceras or {}).items():
        req.add_header(k, v)
    if cuerpo is not None:
        req.add_header('Content-Type', 'application/json')
    def _cuerpo(respuesta):
        crudo = respuesta.read().decode()
        try:
            return json.loads(crudo or '{}')
        except ValueError:
            return {}   # respuestas de texto plano (origen no permitido)

    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, _cuerpo(r), dict(r.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, _cuerpo(exc), dict(exc.headers)


def puerto_libre(numero):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', numero)) != 0


def esperar_servicio(intentos=60):
    for _ in range(intentos):
        try:
            api('GET', '/api/estado')
            return True
        except Exception:
            time.sleep(0.5)
    return False


if not puerto_libre(PUERTO):
    print('FAIL 01 Puerto %d ocupado: no se toca ningún proceso ajeno. '
          'Use VERIUX_QA_PORT con otro puerto.' % PUERTO)
    sys.exit(1)

# ------------------------------ servicio aislado para esta ejecución
srv = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app',
     '--host', '127.0.0.1', '--port', str(PUERTO)],
    cwd=str(root), env={**os.environ},
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    check('01 Servicio local arriba (puerto %d, datos aislados)' % PUERTO,
          esperar_servicio())
    r, d, _ = api('GET', '/api/biblioteca/estado')
    check('02 Los datos de la prueba viven en un directorio temporal propio',
          r == 200 and d.get('directorio') == str(tmp), d.get('directorio'))

    # ---------------- token de vinculación (nunca estático)
    r, d, _ = api('GET', '/api/ext/token-visible')
    token = d.get('token', '')
    check('03 Token de vinculación generado en caliente', r == 200 and len(token) >= 20)
    check('04 El token no está en el repositorio, vive en VERIUX_DATA_DIR',
          (tmp / 'token_ext.txt').exists())

    # el origen de la extensión no puede leer el código de vinculación
    r, _, _ = api('GET', '/api/ext/token-visible', None, {'Origin': ORIGEN_EXT})
    check('05 La extensión no puede leer el código de vinculación', r == 403)

    # ---------------- origen chrome-extension://: rutas permitidas y prohibidas
    r, _, _ = api('POST', '/api/ext/bandeja', {'productos': []},
                  {'Origin': ORIGEN_EXT, 'x-veriux-token': token})
    check('06 La extensión sí puede usar las rutas de la extensión', r == 200)
    r, _, _ = api('GET', '/api/biblioteca/buscar?clave=AC%20010', None,
                  {'Origin': ORIGEN_EXT})
    check('07 La extensión NO puede usar el resto de Veriux', r == 403)

    # ---------------- guardado desde la extensión: entra PENDIENTE
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'Origin': ORIGEN_EXT,
        'x-veriux-token': token,
        'x-veriux-clave': 'AC 010',
        'x-veriux-descripcion': 'PASTA BARRILITO NEGRO',
        'x-veriux-nombre': 'captura-extension',
        'x-veriux-url': 'https://www.google.com/search?tbm=isch',
        'x-veriux-sesion': 'ses-qa',
        'x-veriux-operacion': 'op-qa-1',
    }, datos=png())
    check('08 Guardado desde la extensión', r == 200 and d.get('ok'))
    foto_id = d.get('foto', {}).get('id', '')
    check('09 La fotografía entra PENDIENTE y con procedencia extension',
          d.get('foto', {}).get('aprobada') is False and
          d.get('foto', {}).get('procedencia') == 'extension')

    # ---------------- biblioteca: pendiente, no principal hasta aprobar
    r, d, _ = api('GET', '/api/biblioteca/buscar?clave=AC%20010')
    res = (d.get('resultados') or [{}])[0]
    check('10 La biblioteca muestra la foto pendiente de la extensión',
          r == 200 and res.get('aprobada') is False and
          res.get('procedencia') == 'extension',
          {k: res.get(k) for k in ('clave', 'aprobada', 'procedencia')})
    r, d, _ = api('GET', '/api/biblioteca/principales?claves=AC%20010')
    check('11 Sin aprobar, no es principal (la bandeja no la ve)',
          r == 200 and not d.get('principales'))

    r, d, _ = api('POST', '/api/biblioteca/aprobar',
                  {'foto_id': foto_id, 'clave': 'AC 010'})
    check('12 Aprobación manual desde Veriux', r == 200 and d.get('ok'))
    r, d, _ = api('GET', '/api/biblioteca/principales?claves=AC%20010')
    check('13 Tras aprobar, es la fotografía principal',
          r == 200 and 'AC 010' in (d.get('principales') or {}))

    r, d, _ = api('POST', '/api/ext/bandeja',
                  {'productos': [{'clave': 'AC 010', 'descripcion': 'PASTA',
                                  'consulta': 'pasta'}]},
                  {'Origin': ORIGEN_EXT, 'x-veriux-token': token})
    check('14 La bandeja de la sesión marca el producto con foto',
          r == 200 and d.get('pendientes') == 0 and
          d['productos'][0]['con_foto'] is True)

    # ---------------- revocación
    r, _, _ = api('POST', '/api/ext/revocar', {},
                  {'Origin': ORIGEN_EXT, 'x-veriux-token': token})
    check('15 Revocación aceptada', r == 200)
    r, _, _ = api('POST', '/api/ext/guardar', None, {
        'Origin': ORIGEN_EXT, 'x-veriux-token': token,
        'x-veriux-clave': 'AC 010'}, datos=png())
    check('16 Tras revocar, la extensión vieja queda rechazada', r == 403)
    r, d, _ = api('GET', '/api/ext/token-visible')
    check('17 Tras revocar, el código cambia', bool(d.get('token')) and
          d.get('token') != token)

    # ---------------- el popup permite elegir el puerto del servicio
    popup = (root / 'extension-chrome' / 'popup.js').read_text(encoding='utf-8')
    check('18 El puerto del servicio es configurable en el popup',
          "localStorage.getItem('puerto')" in popup and
          "localStorage.setItem('puerto'" in popup)
finally:
    srv.terminate()          # solo el proceso que arrancó esta prueba
    try:
        srv.wait(timeout=10)
    except subprocess.TimeoutExpired:
        srv.kill()
    shutil.rmtree(tmp, ignore_errors=True)

print()
if fallos:
    print('FALLOS (%d): %s' % (len(fallos), ', '.join(fallos)))
    sys.exit(1)
print('QA_EXT_U02C1: todo PASS (%d comprobaciones deterministas, sin '
      'navegador). Pruebas externas pendientes: Chrome real, menú '
      'contextual nativo, Google Imágenes y Windows.' % 18)
