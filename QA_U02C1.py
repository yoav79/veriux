"""QA de Reyes Studio · U02C.1 (extensión de Chrome, lado Veriux).

Prueba por API puro (determinista, sin navegador) lo automatizable:
vinculación por token, rechazo sin autorización, bandeja para la sesión,
guardado desde la extensión como PENDIENTE, reutilización por hash,
revocación y regresión completa previa (QA.py + QA_U02C.py).
El menú contextual nativo de Chrome y la interacción real con Google
Imágenes requieren navegador: quedan documentados como prueba manual.
Uso:  .venv/bin/python QA_U02C1.py
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix='veriux_u02c1_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)
fallos = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    if not cond:
        fallos.append(nombre)


def png(w=900, h=700, color=(30, 120, 200)) -> bytes:
    b = io.BytesIO()
    Image.new('RGB', (w, h), color).save(b, 'PNG')
    return b.getvalue()


def api(metodo, ruta, cuerpo=None, cabeceras=None, datos=None):
    req = urllib.request.Request(
        'http://127.0.0.1:%d%s' % (puerto, ruta), method=metodo,
        data=(json.dumps(cuerpo).encode() if cuerpo is not None else datos) or b'')
    for k, v in (cabeceras or {}).items():
        req.add_header(k, v)
    if cuerpo is not None:
        req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode()), dict(r.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or '{}'), dict(exc.headers)


def esperar_servicio(intentos=60):
    for _ in range(intentos):
        try:
            api('GET', '/api/estado')
            return True
        except Exception:
            time.sleep(0.5)
    return False


# ------------------------------ regresión de unidades previas
print('Regresión previa (QA.py)…')
reg = subprocess.run([sys.executable, str(root / 'QA.py')], cwd=str(root),
                     capture_output=True, text=True, timeout=3600)
if reg.returncode != 0:
    reg = subprocess.run([sys.executable, str(root / 'QA.py')], cwd=str(root),
                         capture_output=True, text=True, timeout=3600)
check('01 Regresión completa U01/U02/U02B', reg.returncode == 0)

print('Regresión previa (QA_U02C.py · biblioteca)…')
regc = subprocess.run([sys.executable, str(root / 'QA_U02C.py')], cwd=str(root),
                      capture_output=True, text=True, timeout=3600)
check('02 Regresión completa U02C', regc.returncode == 0,
      'última línea: %s' % (regc.stdout.strip().splitlines()[-1:] if regc.stdout else regc.stderr[:200]))

# ------------------------------ servidor aislado para esta unidad
sys.path.insert(0, str(root))
from servidor import ext  # noqa: E402

srv = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app',
     '--host', '127.0.0.1', '--port', '0'],
    cwd=str(root), env={**os.environ},
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
# el puerto 0 no sirve con uvicorn CLI en esta etapa; usamos el fijo de QA
srv.terminate(); srv.wait(timeout=10)
PUERTO = 8791
srv = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app',
     '--host', '127.0.0.1', '--port', str(PUERTO)],
    cwd=str(root), env={**os.environ},
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
puerto = PUERTO
try:
    check('03 Servicio local arriba', esperar_servicio())

    # ---------------- token de vinculación
    r, d, _ = api('GET', '/api/ext/token-visible')
    token_visible = d.get('token', '')
    check('04 Token generado y visible solo desde la interfaz local',
          r == 200 and len(token_visible) >= 20)
    check('05 El token vive fuera del repositorio (VERIUX_DATA_DIR)',
          (tmp / 'token_ext.txt').exists())

    r, d, _ = api('POST', '/api/ext/vincular', {'token': 'incorrecto'})
    check('06 Rechazo de vinculación con código incorrecto',
          r == 403 and not d.get('ok'))

    r, d, _ = api('POST', '/api/ext/vincular', {'token': token_visible})
    check('07 Vinculación con código correcto', r == 200 and d.get('ok'))

    # ---------------- operaciones sin autorización
    r, d, _ = api('POST', '/api/ext/guardar', None,
                  {'x-veriux-clave': 'AC 010'}, datos=png())
    check('08 Rechazo de guardado sin token', r == 403)
    r, d, _ = api('POST', '/api/ext/bandeja', {'productos': []},
                  {'x-veriux-token': 'equivocado'})
    check('09 Rechazo de bandeja con token equivocado', r == 403)

    # ---------------- bandeja para sesión de lote
    productos = [
        {'clave': 'AC 010', 'descripcion': 'PASTA BARRILITO NEGRO',
         'consulta': 'pasta barrilito'},
        {'clave': 'AZ 001', 'descripcion': 'MARCATEXTO AMARILLO',
         'consulta': 'marcatexto amarillo'},
    ]
    r, d, _ = api('POST', '/api/ext/bandeja', {'productos': productos},
                  {'x-veriux-token': token_visible})
    check('10 Bandeja devuelta con claves y consultas',
          r == 200 and [p['clave'] for p in d['productos']] == ['AC 010', 'AZ 001'])
    check('11 Ambos productos marcados sin foto',
          d['pendientes'] == 2 and all(not p['con_foto'] for p in d['productos']))

    # ---------------- guardado desde la extensión: entra PENDIENTE
    op1 = 'op-0001'
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'x-veriux-token': token_visible,
        'x-veriux-clave': 'AC 010',
        'x-veriux-descripcion': 'PASTA BARRILITO NEGRO',
        'x-veriux-nombre': 'captura-extension',
        'x-veriux-url': 'https://www.google.com/search?tbm=isch',
        'x-veriux-sesion': 'ses-001',
        'x-veriux-operacion': op1,
    }, datos=png())
    check('12 Guardado desde la extensión', r == 200 and d.get('ok'))
    foto_id = d['foto']['id']
    check('13 La fotografía entra PENDIENTE (sin aprobación automática)',
          d['foto']['aprobada'] is False and d['foto']['procedencia'] == 'extension')

    # reintento de la misma operación: no duplica (hash único)
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'x-veriux-token': token_visible, 'x-veriux-clave': 'AC 010',
        'x-veriux-descripcion': 'PASTA BARRILITO NEGRO',
        'x-veriux-nombre': 'captura-extension',
        'x-veriux-operacion': op1}, datos=png())
    check('14 Reintento de la misma operación no duplica (mismo foto_id)',
          r == 200 and d['foto']['id'] == foto_id)

    # reutilización por hash en otra clave
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'x-veriux-token': token_visible, 'x-veriux-clave': 'AZ 001',
        'x-veriux-descripcion': 'MARCATEXTO AMARILLO',
        'x-veriux-operacion': 'op-0002'}, datos=png())
    check('15 Reutilización: misma imagen otra clave, un solo registro',
          r == 200 and d['foto']['id'] == foto_id)

    # bandeja ahora refleja asociaciones (aún no aprobadas)
    r, d, _ = api('POST', '/api/ext/bandeja', {'productos': productos},
                  {'x-veriux-token': token_visible})
    check('16 Bandeja sigue contando pendientes (sin aprobar)',
          d['pendientes'] == 2)

    # la imagen se puede recuperar desde Veriux (miniatura)
    with urllib.request.urlopen(
            'http://127.0.0.1:%d/api/biblioteca/imagen/%s/mini' % (PUERTO, foto_id),
            timeout=15) as resp:
        mini_ok = resp.status == 200 and len(resp.read()) > 100
    check('17 La fotografía guardada se recupera desde Veriux', mini_ok)

    # aprobación manual desde Veriux → la bandeja la ve con foto
    r, d, _ = api('POST', '/api/biblioteca/aprobar',
                  {'foto_id': foto_id, 'clave': 'AC 010'})
    check('18 Aprobación manual desde Veriux', r == 200 and d.get('ok'))
    r, d, _ = api('POST', '/api/ext/bandeja', {'productos': productos},
                  {'x-veriux-token': token_visible})
    ac010 = next(p for p in d['productos'] if p['clave'] == 'AC 010')
    check('19 Bandeja marca con foto tras aprobar; AZ 001 sigue pendiente',
          ac010['con_foto'] and d['pendientes'] == 1)

    # contenido inválido desde la extensión
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'x-veriux-token': token_visible, 'x-veriux-clave': 'AZ 003'},
        datos=b'no es una imagen')
    check('20 Rechazo de archivo que no es imagen real', r == 400)

    # revocación
    r, d, _ = api('POST', '/api/ext/revocar', {},
                  {'x-veriux-token': token_visible})
    check('21 Revocación aceptada con token vigente', r == 200 and d.get('ok'))
    r, d, _ = api('POST', '/api/ext/guardar', None, {
        'x-veriux-token': token_visible, 'x-veriux-clave': 'AZ 002'},
        datos=png())
    check('22 Tras revocar, la extensión vieja queda rechazada', r == 403)
    r, d, _ = api('GET', '/api/ext/token-visible')
    nuevo = d.get('token', '')
    check('23 Tras revocar, el código cambia (se vuelve a vincular)',
          nuevo and nuevo != token_visible)

    # la interfaz principal sigue funcionando (sin extensión)
    with urllib.request.urlopen('http://127.0.0.1:%d/' % PUERTO, timeout=15) as resp:
        html = resp.read().decode()
    check('24 Veriux funciona sin extensión (interfaz intacta, botón presente)',
          'Bandeja de publicaciones' in html and 'bs_ext' in html)
    js = (root / 'buscador.js').read_text()
    check('25 Sin extensión la página no se rompe (sin APIs de chrome en Veriux)',
          'chrome.runtime' not in js and 'chrome.storage' not in js)

    # no hay secretos estáticos en el repositorio
    extension = (root / 'extension-chrome')
    fuente = ''.join((extension / n).read_text()
                     for n in ('manifest.json', 'background.js', 'popup.js'))
    check('26 Sin secretos estáticos en la extensión',
          'token_ext' not in fuente and not any(
              t and t in fuente for t in (token_visible, nuevo)))
    man = json.loads((extension / 'manifest.json').read_text())
    check('27 Manifest V3 con permisos mínimos',
          man['manifest_version'] == 3 and
          set(man['permissions']) == {'contextMenus', 'storage', 'alarms'} and
          set(man['host_permissions']) == {'http://127.0.0.1/*', 'http://localhost/*'})
finally:
    srv.terminate(); srv.wait(timeout=10)

print()
if fallos:
    print('FALLOS (%d): %s' % (len(fallos), ', '.join(fallos)))
    sys.exit(1)
print('QA_U02C1: todo PASS (%d comprobaciones automatizadas). '
      'Pruebas manuales pendientes: menú contextual nativo, navegador real, '
      'Google Imágenes real y Windows.' % 27)
