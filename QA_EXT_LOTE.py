"""QA de la integración de la extensión de Chrome con la sesión de búsqueda
persistente (U02C.1-R01B.2B) · parte determinista, sin navegador.

Comprueba el CONTRATO entre la extensión y el servicio local: la extensión
es cliente del lote y el servicio (SQLite) es la autoridad. Todo por HTTP
contra el servicio local, con datos aislados por ejecución.

Comprobado aquí:
  - la extensión recupera el lote vigente con su token y sin él no entra;
  - pide el producto siguiente (sin avanzar dos posiciones por doble clic);
  - guarda la fotografía: marca CAPTURED, la deja PENDIENTE de aprobación;
  - repetir la misma captura no duplica nada; repetirla con otra imagen se
    rechaza;
  - tras capturar, el siguiente producto es otro (avance automático);
  - puede cambiar la consulta y omitir un producto;
  - la extensión NO guarda copia del estado del lote en el navegador;
  - las dos familias de rutas siguen separadas (la extensión no toca
    /api/lote/*).

Lo que queda FUERA de este archivo (prueba externa/manual): Chrome real con
la extensión cargada, el menú contextual nativo, Google Imágenes y Windows.

Uso:  .venv/bin/python QA_EXT_LOTE.py
Variables de entorno opcionales:
  VERIUX_QA_PORT   puerto del servicio de prueba (por defecto 8794)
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
PUERTO = int(os.environ.get('VERIUX_QA_PORT') or 8794)
ORIGEN_EXT = 'chrome-extension://ficheroextensionalparapruebas'

tmp = Path(tempfile.mkdtemp(prefix='veriux_qa_extlote_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)  # datos aislados de esta ejecución
fallos = []
comprobaciones = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    comprobaciones.append(nombre)
    if not cond:
        fallos.append(nombre)


def png(w=700, h=500, color=(140, 30, 30)) -> bytes:
    b = io.BytesIO()
    Image.new('RGB', (w, h), color).save(b, 'PNG')
    return b.getvalue()


def api(metodo, ruta, cuerpo=None, cabeceras=None, datos=None, origen=None):
    req = urllib.request.Request(
        'http://127.0.0.1:%d%s' % (PUERTO, ruta), method=metodo,
        data=(json.dumps(cuerpo).encode() if cuerpo is not None else datos) or b'')
    for k, v in (cabeceras or {}).items():
        req.add_header(k, v)
    if origen:
        req.add_header('Origin', origen)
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
    if not esperar_servicio():
        print('FAIL 02 El servicio local no arrancó en el puerto %d.' % PUERTO)
        sys.exit(1)

    token = api('GET', '/api/ext/token-visible')[1].get('token', '')
    check('01 La extensión tiene un token de vinculación', bool(token))

    # ---------------- el lote lo crea la interfaz local (autoridad)
    productos = [{'clave': 'AC %03d' % i, 'descripcion': 'Producto %d' % i,
                  'consulta': 'producto %d' % i} for i in range(1, 11)]
    r, d, _ = api('POST', '/api/lote/crear', {'productos': productos})
    lote_id = d.get('lote_id', '')
    check('02 La interfaz local crea el lote de 10 productos',
          r == 200 and len(d.get('productos') or []) == 10, d.get('estado'))

    # ---------------- la extensión entra con su token
    r, d, _ = api('GET', '/api/ext/lote/vigente')
    check('03 Sin token la extensión no lee el lote', r == 403, r)

    r, d, _ = api('GET', '/api/ext/lote/vigente', cabeceras={
        'x-veriux-token': token}, origen=ORIGEN_EXT)
    vigente = d.get('lote') or {}
    check('04 La extensión recupera el lote vigente',
          r == 200 and vigente.get('lote_id') == lote_id and
          len(vigente.get('productos') or []) == 10, vigente.get('estado'))

    r, d, _ = api('GET', '/api/lote/vigente')
    check('05 La extensión y la interfaz ven el mismo lote',
          (d.get('lote') or {}).get('lote_id') == lote_id)

    # las dos familias de rutas siguen separadas
    r, d, _ = api('GET', '/api/lote/vigente', origen=ORIGEN_EXT)
    check('06 La extensión no alcanza las rutas de la interfaz local',
          r == 403, r)

    r, d, _ = api('POST', '/api/ext/lote/%s/iniciar' % lote_id,
                  cabeceras={'x-veriux-token': token})
    check('07 La extensión puede iniciar el lote', r == 200 and
          d.get('estado') == 'ACTIVE', d.get('estado'))

    # ---------------- siguiente producto
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_id,
                  cabeceras={'x-veriux-token': token})
    primero = (d.get('producto') or {}).get('clave', '')
    r, d2, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_id,
                   cabeceras={'x-veriux-token': token})
    segundo = (d2.get('producto') or {}).get('clave', '')
    check('08 La extensión pide el producto siguiente',
          r == 200 and primero == 'AC 001', primero)
    check('09 Un doble clic no avanza dos posiciones',
          segundo == primero, segundo)

    # ---------------- captura de la fotografía
    cab = {'x-veriux-token': token, 'x-veriux-clave': primero,
           'x-veriux-operacion': 'op-qa-lote-1', 'x-veriux-nombre': 'qa.png',
           'x-veriux-url': 'https://www.google.com/search?tbm=isch'}
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_id, datos=png(),
                  cabeceras=cab)
    foto_id = d.get('foto_id', '')
    check('10 La captura marca el producto como CAPTURED',
          r == 200 and d.get('ok') and
          (d.get('producto') or {}).get('estado') == 'CAPTURED',
          (d.get('producto') or {}).get('estado'))

    r, d, _ = api('GET', '/api/biblioteca/buscar?clave=%s' %
                  primero.replace(' ', '%20'))
    resultado = (d.get('resultados') or [{}])[0]
    r2, d2, _ = api('GET', '/api/biblioteca/principales?claves=%s' %
                    primero.replace(' ', '%20'))
    check('11 La fotografía queda PENDIENTE de aprobación',
          resultado.get('aprobada') is False and
          resultado.get('procedencia') == 'extension' and
          not (d2.get('principales') or {}).get(primero),
          resultado.get('aprobada'))

    # la misma operación repetida no duplica efectos
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_id, datos=png(),
                  cabeceras=cab)
    check('12 Repetir la misma captura no duplica efectos',
          r == 200 and d.get('repetido') is True and
          d.get('foto_id') == foto_id, d.get('foto_id'))

    r, d, _ = api('GET', '/api/biblioteca/buscar?clave=%s' %
                  primero.replace(' ', '%20'))
    check('13 La repetición no crea una segunda fotografía',
          len(d.get('resultados') or []) == 1,
          len(d.get('resultados') or []))

    # misma operación con contenido incompatible: se rechaza
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_id,
                  datos=png(color=(10, 200, 10)), cabeceras=cab)
    check('14 Repetir con otra imagen se rechaza', r == 409, r)

    # ---------------- avance automático
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_id,
                  cabeceras={'x-veriux-token': token})
    siguiente = (d.get('producto') or {}).get('clave', '')
    check('15 Tras capturar, el siguiente producto es otro',
          r == 200 and siguiente == 'AC 002', siguiente)

    r, d, _ = api('GET', '/api/ext/lote/%s/resumen' % lote_id,
                  cabeceras={'x-veriux-token': token})
    check('16 El resumen refleja el avance',
          d.get('capturados') == 1 and d.get('en_busqueda') == 1 and
          d.get('total') == 10, d.get('porcentaje_avance'))

    # ---------------- consulta y omisión desde la extensión
    r, d, _ = api('POST', '/api/ext/lote/%s/consulta' % lote_id,
                  {'clave': siguiente, 'consulta': 'producto dos otra vez'},
                  cabeceras={'x-veriux-token': token})
    check('17 La extensión cambia la consulta del producto',
          r == 200 and d.get('consulta') == 'producto dos otra vez',
          d.get('consulta'))

    r, d, _ = api('POST', '/api/ext/lote/%s/omitir' % lote_id,
                  {'clave': siguiente}, cabeceras={'x-veriux-token': token})
    omitidos = [p for p in (d.get('productos') or [])
                if p.get('clave') == siguiente]
    check('18 La extensión omite un producto',
          r == 200 and omitidos and omitidos[0].get('estado') == 'SKIPPED',
          omitidos[0].get('estado') if omitidos else '')

    # ---------------- una foto que no es de esa clave se rechaza
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_id, datos=png(),
                  cabeceras={'x-veriux-token': token,
                             'x-veriux-clave': 'AC 003',
                             'x-veriux-operacion': 'op-qa-lote-2',
                             'x-veriux-foto-id': foto_id})
    check('19 Una fotografía de otra clave se rechaza', r == 400, r)

    # ---------------- el lote termina solo
    for i in range(3, 11):
        clave = 'AC %03d' % i
        api('POST', '/api/ext/lote/%s/omitir' % lote_id, {'clave': clave},
            cabeceras={'x-veriux-token': token})
    r, d, _ = api('GET', '/api/ext/lote/vigente',
                  cabeceras={'x-veriux-token': token})
    check('20 El lote termina cuando no queda nada por buscar',
          r == 200 and d.get('lote') is None, d.get('lote'))

    # ---------------- la extensión no guarda copia del estado del lote
    popup = (root / 'extension-chrome' / 'popup.js').read_text(encoding='utf-8')
    fondo = (root / 'extension-chrome' / 'background.js').read_text(encoding='utf-8')
    manifiesto = (root / 'extension-chrome' / 'manifest.json').read_text(
        encoding='utf-8')
    check('21 La extensión no guarda el estado del lote en el navegador',
          'sesion.indice' not in popup and 'sesion.productos' not in popup and
          'sesion.indice' not in fondo and 'sesion.productos' not in fondo and
          "storage.session.set({ sesion" not in fondo)
    check('22 La extensión consulta la API del lote',
          '/api/ext/lote/vigente' in popup and
          '/siguiente' in popup and '/captura' in popup)
    check('23 La extensión ya no maneja el estado del lote por mensajes',
          "'lote-iniciar'" not in fondo and "'lote-avanzar'" not in fondo and
          "'lote-guardado'" not in fondo)
    check('24 La extensión no pide permisos nuevos',
          '"tabs"' not in manifiesto and '"scripting"' not in manifiesto and
          '"activeTab"' not in manifiesto)
finally:
    srv.terminate()          # solo el proceso que arrancó esta prueba
    try:
        srv.kill()
    except Exception:
        pass
    shutil.rmtree(tmp, ignore_errors=True)

print()
if fallos:
    print('FALLOS (%d): %s' % (len(fallos), ', '.join(fallos)))
    sys.exit(1)
print('QA_EXT_LOTE: todo PASS (%d comprobaciones deterministas, sin '
      'navegador). Pruebas externas pendientes: Chrome real con la extensión '
      'cargada, menú contextual nativo, Google Imágenes y Windows.'
      % len(comprobaciones))
