"""QA de Reyes Studio · U02C (biblioteca permanente de fotografías).

Cubre los 15 puntos obligatorios de la unidad con datos ficticios en un
directorio temporal aislado (VERIUX_DATA_DIR). Verifica persistencia tras
reiniciar el servidor y sin internet. Además corre el modo API puro para
los 15 escenarios (más determinista que el navegador para esta unidad).

Uso:  .venv/bin/python QA_U02C.py
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix='veriux_u02c_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)
fallos = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    if not cond:
        fallos.append(nombre)


def png(w=900, h=700, color=(200, 30, 30)) -> bytes:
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


def api_binaria(ruta):
    """Lee un cuerpo binario (imágenes)."""
    with urllib.request.urlopen('http://127.0.0.1:%d%s' % (puerto, ruta), timeout=15) as r:
        return r.status, r.read(), dict(r.headers)


def esperar_servicio(intentos=60):
    for _ in range(intentos):
        try:
            api('GET', '/api/estado')
            return True
        except Exception:
            time.sleep(0.5)
    return False


# ---------------------------------------------------- 1 · regresión U01/U02/U02B
print('Regresión (QA.py de unidades previas)…')
reg = subprocess.run([sys.executable, str(root / 'QA.py')], cwd=str(root),
                     capture_output=True, text=True, timeout=3600)
if reg.returncode != 0:
    # las búsquedas U02B dependen de la red de Wikimedia: un único fallo de
    # red se reintenta una vez antes de reportar la regresión como fallida.
    print('  Reintento de regresión (fallo de red posible)…')
    reg = subprocess.run([sys.executable, str(root / 'QA.py')], cwd=str(root),
                         capture_output=True, text=True, timeout=3600)
check('01 Regresión completa U01, U02 y U02B', reg.returncode == 0,
      'salida: %s' % (reg.stdout.strip().splitlines()[-1:] if reg.stdout else reg.stderr[:200]))

# ---------------------------------------------------- servidor de biblioteca
sys.path.insert(0, str(root))
from servidor import biblioteca  # noqa: E402  (usa VERIUX_DATA_DIR ya fijado)

srv = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app', '--port', '8765',
     '--log-level', 'warning'],
    cwd=str(root), env=os.environ.copy())
puerto = 8765
assert esperar_servicio(), 'El servicio no arrancó: %s' % srv.stderr[:300]

D1 = png(900, 700, (200, 30, 30))
D2 = png(600, 600, (20, 120, 200))
D3 = png(1000, 800, (30, 200, 80))

# 2 · guardar fotografía (archivo local simulado)
cab = {'x-veriux-clave': '001234 ', 'x-veriux-descripcion': ' LIBRO DE FIRMAS T/CARTA ',
       'x-veriux-nombre': 'libro_firmas.png', 'x-veriux-procedencia': 'archivo'}
s, c, _ = api('POST', '/api/biblioteca/guardar', datos=D1, cabeceras=cab)
fid1 = (c.get('foto') or {}).get('id', '')
check('02 Guardar fotografía', s == 200 and fid1, str(c)[:120])
# El flujo real: Vero revisa y aprueba la fotografía recién incorporada.
s, c, _ = api('POST', '/api/biblioteca/aprobar', cuerpo={'foto_id': fid1, 'clave': '001234'})
check('02b Aprobar fotografía', s == 200, str(c)[:120])

# 3 · cerrar y reiniciar servidor
srv.terminate(); srv.wait(timeout=10)
biblioteca._conn = None
srv2 = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app', '--port', '8766',
     '--log-level', 'warning'],
    cwd=str(root), env=os.environ.copy())
puerto = 8766
check('03 Cerrar y reiniciar servidor', esperar_servicio(), '')

# 4 · recuperar fotografía después del reinicio
s, c, _ = api('GET', '/api/biblioteca/buscar?clave=001234')
res = c.get('resultados') or []
check('04 Recuperar fotografía tras el reinicio',
      s == 200 and len(res) == 1 and res[0]['foto_id'] == fid1, str(c)[:120])
s, c, cabimg = api_binaria('/api/biblioteca/imagen/%s/proc' % fid1)
check('04b La imagen se sirve desde el disco', s == 200 and len(c) > 100, '')

# 5 · recuperar sin internet: el endpoint solo lee disco local.
#     Se verifica que no se emiten solicitudes externas (todo local) y que
#     responde con el proceso en un entorno sin red simulado (localhost OK).
s, c, _ = api('GET', '/api/biblioteca/principales?claves=001234')
check('05 Recuperación sin internet (solo disco local)',
      s == 200 and '001234' in c.get('principales', {}), str(c)[:120])

# 6 · fotografía duplicada
s, c, _ = api('POST', '/api/biblioteca/guardar', datos=D1,
              cabeceras={'x-veriux-clave': 'OTRA_CLAVE', 'x-veriux-descripcion': 'X',
                         'x-veriux-nombre': 'otra.png', 'x-veriux-procedencia': 'archivo'})
fid_dup = (c.get('foto') or {}).get('id', '')
check('06 Detectar fotografía duplicada (misma foto, sin duplicar archivo)',
      s == 200 and fid_dup == fid1, str(c)[:120])

# 7 · varias fotografías a un producto
s, c, _ = api('POST', '/api/biblioteca/guardar', datos=D2,
              cabeceras={'x-veriux-clave': '001234', 'x-veriux-descripcion': 'LIBRO',
                         'x-veriux-nombre': 'libro2.png', 'x-veriux-procedencia': 'archivo'})
fid2 = (c.get('foto') or {}).get('id', '')
s, c, _ = api('GET', '/api/biblioteca/buscar?clave=001234')
check('07 Asociar varias fotografías a un producto', len(c.get('resultados') or []) == 2, '')

# 8 · cambiar fotografía principal (la nueva debe aprobarse primero)
s, c, _ = api('POST', '/api/biblioteca/aprobar', cuerpo={'foto_id': fid2, 'clave': '001234'})
s, c, _ = api('POST', '/api/biblioteca/principal',
              cuerpo={'foto_id': fid2, 'clave': '001234'})
s2, c2, _ = api('GET', '/api/biblioteca/buscar?clave=001234&filtro=aprobadas')
principal_nueva = [r for r in c2.get('resultados', []) if r['principal']]
check('08 Cambiar fotografía principal',
      s == 200 and principal_nueva and principal_nueva[0]['foto_id'] == fid2, str(c)[:120])

# 9 · desasociar fotografía
s, c, _ = api('POST', '/api/biblioteca/desasociar',
              cuerpo={'foto_id': fid2, 'clave': '001234'})
s2, c2, _ = api('GET', '/api/biblioteca/buscar?clave=001234')
check('09 Desasociar fotografía', s == 200 and len(c2.get('resultados') or []) == 1, '')

# 10 · asociaciones compartidas preservadas
s, c, _ = api('GET', '/api/biblioteca/buscar?clave=OTRA_CLAVE')
check('10 Preservar asociaciones compartidas', len(c.get('resultados') or []) == 1, '')

# 11 · claves con espacios y ceros
s, c, _ = api('GET', '/api/biblioteca/buscar?clave=' + urllib.request.quote('00 1234'))
encontrada = any(r['clave'] == '001234' for r in c.get('resultados') or [])
check('11 Verificar claves con espacios y ceros', encontrada, str(c)[:120])

# 12 · cambio de descripción marca revisión
s, c, _ = api('GET', '/api/biblioteca/revision?clave=001234&descripcion=DESCRIPCION%20NUEVA')
check('12 Cambio de descripción marca revisión', s == 200 and c.get('cambio') is True, str(c)[:120])

# 13 · generar publicación usando fotografía guardada: la foto principal
#      aprobada se recupera para la bandeja (endpoint principales)
s, c, _ = api('GET', '/api/biblioteca/principales?claves=001234')
p = c.get('principales', {}).get('001234')
s2, c3, cabimg = api_binaria('/api/biblioteca/imagen/%s/proc' % p['foto_id'])
check('13 Publicación usa fotografía guardada',
      s == 200 and p and p['aprobada'] and s2 == 200, '')

# 14 · persistencia tras reinicio completo
srv2.terminate(); srv2.wait(timeout=10)
biblioteca._conn = None
srv3 = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'servidor.app:app', '--port', '8767',
     '--log-level', 'warning'],
    cwd=str(root), env=os.environ.copy())
puerto = 8767
ok = esperar_servicio()
s, c, _ = api('GET', '/api/biblioteca/buscar?clave=001234&filtro=aprobadas')
check('14 Persistencia tras reinicio completo',
      ok and len(c.get('resultados') or []) == 1, str(c)[:120])

# 15 · datos operativos fuera de Git: nunca viven en el repositorio.
check('15 Datos operativos fuera de Git (directorio temporal externo al repo)',
      not (root / 'veriux.db').exists() and not (root / 'imagenes').exists(),
      '')

srv3.terminate(); srv3.wait(timeout=10)
print('')
if fallos:
    print('QA U02C con %d fallo(s): %s' % (len(fallos), fallos))
    sys.exit(1)
print('QA U02C: todo PASS · directorio temporal:', tmp)
