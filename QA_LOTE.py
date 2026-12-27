"""QA de la sesión persistente de búsqueda de fotografías (U02C.1-R01B.1).

Prueba por API puro (determinista, sin navegador, sin red) el servicio
local y el SQLite reales, con almacenamiento temporal aislado:
creación y límites del lote, claves duplicadas, único lote vigente,
recuperación tras reiniciar, reutilización de fotografías aprobadas,
omisión, captura idempotente, fotografía de otra clave, pausa/continuación,
cancelación, finalización, autorización de la extensión y conservación de
la biblioteca existente.

Uso:  .venv/bin/python QA_LOTE.py
"""
from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix='veriux_lote_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)
fallos = []
comprobaciones = []
PUERTO = 8793
puerto = PUERTO


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    comprobaciones.append(nombre)
    if not cond:
        fallos.append(nombre)


def png(color=(30, 120, 200)) -> bytes:
    b = io.BytesIO()
    Image.new('RGB', (900, 700), color).save(b, 'PNG')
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
            return r.status, json.loads(r.read().decode() or '{}'), dict(r.headers)
    except urllib.error.HTTPError as exc:
        crudo = exc.read().decode()
        try:
            cuerpo = json.loads(crudo or '{}')
        except ValueError:
            cuerpo = {'error': crudo}
        return exc.code, cuerpo, dict(exc.headers)


def esperar_servicio(intentos=60):
    for _ in range(intentos):
        try:
            api('GET', '/api/estado')
            return True
        except Exception:
            time.sleep(0.5)
    return False


def arrancar():
    return subprocess.Popen(
        [sys.executable, '-m', 'uvicorn', 'servidor.app:app',
         '--host', '127.0.0.1', '--port', str(PUERTO)],
        cwd=str(root), env={**os.environ},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def parar(proc):
    proc.terminate()
    proc.wait(timeout=15)


def cuenta(tabla):
    with sqlite3.connect(str(tmp / 'veriux.db')) as conn:
        return conn.execute('SELECT COUNT(*) FROM %s' % tabla).fetchone()[0]


# ---------------------------------------------------------------- arranque
srv = arrancar()
try:
    check('00 Servicio local arriba', esperar_servicio())

    # ---------------- biblioteca de apoyo: dos productos con foto aprobada
    r, d, _ = api('POST', '/api/biblioteca/guardar', None,
                  {'x-veriux-clave': 'AC 010',
                   'x-veriux-descripcion': 'PASTA BARRILITO NEGRO',
                   'x-veriux-nombre': 'ac010'}, datos=png((200, 30, 30)))
    foto_ac = d.get('foto', {}).get('id')
    r, d, _ = api('POST', '/api/biblioteca/aprobar',
                  {'foto_id': foto_ac, 'clave': 'AC 010'})
    r, d, _ = api('POST', '/api/biblioteca/guardar', None,
                  {'x-veriux-clave': 'AZ 001',
                   'x-veriux-descripcion': 'MARCATEXTO AMARILLO',
                   'x-veriux-nombre': 'az001'}, datos=png((30, 200, 30)))
    foto_az = d.get('foto', {}).get('id')
    api('POST', '/api/biblioteca/aprobar', {'foto_id': foto_az, 'clave': 'AZ 001'})
    # foto asociada a OTRA clave (para el rechazo de fotografía ajena)
    api('POST', '/api/biblioteca/guardar', None,
        {'x-veriux-clave': 'OTRA 999', 'x-veriux-nombre': 'otra'},
        datos=png((10, 10, 10)))
    fotos_antes = cuenta('fotos')
    asoc_antes = cuenta('asociaciones')

    # ------------------------------------------------ 01 crear lote de 10
    productos = [{'clave': 'PR %03d' % n, 'descripcion': 'PRODUCTO %d' % n,
                  'consulta': 'producto %d' % n} for n in range(1, 11)]
    r, d, _ = api('POST', '/api/lote/crear', {'productos': productos})
    lote_a = d.get('lote_id')
    items = d.get('productos', [])
    check('01 Crear lote con 10 productos',
          r == 200 and d.get('estado') == 'READY' and len(items) == 10,
          'id=%s' % lote_a)
    check('01b Orden original de la bandeja conservado',
          [p['clave'] for p in items] == [p['clave'] for p in productos] and
          [p['posicion'] for p in items] == list(range(1, 11)))
    check('01c Sin claves duplicadas y con espacios internos y ceros',
          all(p['clave'] == p['clave'].strip() for p in items) and
          items[0]['clave'] == 'PR 001')

    # ------------------------------------------------ 02 once productos
    r, d, _ = api('POST', '/api/lote/crear',
                  {'productos': [{'clave': 'PR %03d' % n} for n in range(1, 12)]})
    check('02 Rechazar producto número 11', r == 400, d.get('error', ''))

    # ------------------------------------------------ 03 claves duplicadas
    r, d, _ = api('POST', '/api/lote/crear', {'productos': [
        {'clave': 'PR 001'}, {'clave': 'PR 002'}, {'clave': 'PR 001'}]})
    check('03 Rechazar claves duplicadas', r == 400, d.get('error', ''))

    # ------------------------------------------------ 04 un solo lote
    r, d, _ = api('POST', '/api/lote/crear', {'productos': [{'clave': 'OTRO 1'}]})
    check('04 Impedir segundo lote vigente', r == 409, d.get('error', ''))

    # ------------------------------------------------ 05 reinicio del servicio
    parar(srv)
    srv = arrancar()
    esperar_servicio()
    r, d, _ = api('GET', '/api/lote/vigente')
    lote_b = (d.get('lote') or {}).get('lote_id')
    check('05 Recuperar lote después de reiniciar',
          r == 200 and lote_b == lote_a and
          len((d.get('lote') or {}).get('productos', [])) == 10)

    # ------------------------------------------------ iniciar y avanzar
    r, d, _ = api('POST', '/api/lote/%s/iniciar' % lote_a)
    check('05b Iniciar lote', r == 200 and d.get('estado') == 'ACTIVE')

    # ------------------------------------------------ 07 omitir producto
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
                  {'x-veriux-token': 'x'})
    check('07a Rechazar siguiente sin token', r == 403)

    # token real de la extensión
    r, d, _ = api('GET', '/api/ext/token-visible')
    token = d.get('token', '')

    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
                  {'x-veriux-token': token})
    primero = (d.get('producto') or {}).get('clave')
    r2, d2, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
                    {'x-veriux-token': token})
    check('07 Omitir producto y no avanzar dos posiciones',
          primero == 'PR 001' and
          (d2.get('producto') or {}).get('clave') == 'PR 001' and
          d2.get('resumen', {}).get('en_busqueda') == 1,
          'primero=%s' % primero)
    r, d, _ = api('POST', '/api/lote/%s/omitir' % lote_a, {'clave': 'PR 001'})
    check('07b Producto omitido',
          r == 200 and
          next(p for p in d['productos'] if p['clave'] == 'PR 001')['estado']
          == 'SKIPPED')

    # ------------------------------------------------ 11 pausar y continuar
    r, d, _ = api('POST', '/api/lote/%s/pausar' % lote_a)
    check('11 Pausar lote', r == 200 and d.get('estado') == 'PAUSED')
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
                  {'x-veriux-token': token})
    check('11b En pausa no se avanza', r == 409, d.get('error', ''))
    r, d, _ = api('POST', '/api/lote/%s/continuar' % lote_a)
    check('11c Continuar lote', r == 200 and d.get('estado') == 'ACTIVE')

    # ------------------------------------------------ 08 captura válida
    api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
        {'x-veriux-token': token})
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_a, None, {
        'x-veriux-token': token,
        'x-veriux-clave': 'PR 002',
        'x-veriux-operacion': 'op-lote-1',
        'x-veriux-nombre': 'captura-lote',
        'x-veriux-url': 'https://www.google.com/search?tbm=isch',
    }, datos=png((120, 40, 200)))
    foto_captura = d.get('foto_id')
    check('08 Registrar captura válida',
          r == 200 and d.get('ok') and
          d.get('producto', {}).get('estado') == 'CAPTURED' and
          bool(foto_captura),
          'estado=%s' % d.get('producto', {}).get('estado'))

    # ------------------------------------------------ 09 idempotencia
    fotos_pre = cuenta('fotos')
    asoc_pre = cuenta('asociaciones')
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_a, None, {
        'x-veriux-token': token,
        'x-veriux-clave': 'PR 002',
        'x-veriux-operacion': 'op-lote-1',
        'x-veriux-nombre': 'captura-lote',
    }, datos=png((120, 40, 200)))
    check('09 Repetir captura sin duplicar efectos',
          r == 200 and d.get('repetido') is True and
          d.get('foto_id') == foto_captura and
          cuenta('fotos') == fotos_pre and cuenta('asociaciones') == asoc_pre)
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_a, None, {
        'x-veriux-token': token,
        'x-veriux-clave': 'PR 002',
        'x-veriux-operacion': 'op-lote-1',
    }, datos=png((90, 90, 250)))
    check('09b Operación repetida con contenido incompatible se rechaza',
          r == 409, d.get('error', ''))

    # ------------------------------------------------ 10 foto de otra clave
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_a, None,
                  {'x-veriux-token': token})
    clave_actual = (d.get('producto') or {}).get('clave')
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_a, None, {
        'x-veriux-token': token,
        'x-veriux-clave': clave_actual,
        'x-veriux-operacion': 'op-lote-ajena',
        'x-veriux-foto-id': foto_ac,  # foto aprobada de OTRA clave
    })
    check('10 Rechazar fotografía de otra clave',
          r == 400 and 'no corresponde' in d.get('error', ''),
          d.get('error', ''))
    r, d, _ = api('GET', '/api/lote/%s' % lote_a)
    estado_actual = next((p['estado'] for p in d['productos']
                          if p['clave'] == clave_actual), None)
    check('10b El producto no se marca CAPTURED si la foto es ajena',
          estado_actual != 'CAPTURED')

    # ------------------------------------------------ 13 completar lote
    for clave in [p['clave'] for p in d['productos']
                  if p['estado'] in ('PENDING', 'SEARCHING')]:
        api('POST', '/api/lote/%s/omitir' % lote_a, {'clave': clave})
    r, d, _ = api('GET', '/api/lote/%s' % lote_a)
    check('13 Completar lote',
          d.get('estado') == 'COMPLETED' and bool(d.get('terminado')),
          'estado=%s' % d.get('estado'))

    # ------------------------------------------------ 14 todo reutilizado
    r, d, _ = api('POST', '/api/lote/crear', {'productos': [
        {'clave': 'AC 010', 'descripcion': 'PASTA BARRILITO NEGRO'},
        {'clave': 'AZ 001', 'descripcion': 'MARCATEXTO AMARILLO'}]})
    check('14 Completar lote totalmente reutilizado',
          r == 200 and d.get('estado') == 'COMPLETED' and
          all(p['estado'] == 'REUSED' for p in d.get('productos', [])),
          'estado=%s' % d.get('estado'))

    # ------------------------------------------------ 06 reutilización
    r, d, _ = api('POST', '/api/lote/crear', {'productos': [
        {'clave': 'AC 010', 'descripcion': 'PASTA BARRILITO NEGRO'},
        {'clave': 'PR 001', 'descripcion': 'PRODUCTO 1'}]})
    lote_c = d.get('lote_id')
    estados = {p['clave']: p['estado'] for p in d.get('productos', [])}
    check('06 Reutilizar fotografías aprobadas',
          r == 200 and estados.get('AC 010') == 'REUSED' and
          estados.get('PR 001') == 'PENDING' and
          next(p for p in d['productos']
               if p['clave'] == 'AC 010')['foto_id'] == foto_ac,
          str(estados))

    # ------------------------------------------------ 17 resumen y orden
    r, d, _ = api('GET', '/api/lote/%s/resumen' % lote_c)
    check('17 Verificar resumen y orden de productos',
          r == 200 and d.get('total') == 2 and d.get('reutilizados') == 1 and
          d.get('pendientes') == 1 and d.get('en_busqueda') == 0 and
          d.get('capturados') == 0 and d.get('omitidos') == 0 and
          d.get('porcentaje_avance') == 50.0 and
          (d.get('producto_actual') or {}).get('clave') == 'PR 001',
          str({k: v for k, v in d.items() if k != 'producto_actual'}))
    r, d, _ = api('GET', '/api/lote/%s' % lote_c)
    check('17b Orden de productos en el lote',
          [p['posicion'] for p in d['productos']] == [1, 2] and
          [p['clave'] for p in d['productos']] == ['AC 010', 'PR 001'])

    # ------------------------------------------------ 15 autorización
    r, d, _ = api('GET', '/api/ext/lote/vigente')
    check('15 Rechazar solicitudes sin autorización',
          r == 403 and api('GET', '/api/ext/lote/%s' % lote_c)[0] == 403 and
          api('POST', '/api/ext/lote/%s/siguiente' % lote_c, None,
              {'x-veriux-token': 'equivocado'})[0] == 403 and
          api('POST', '/api/ext/lote/%s/captura' % lote_c, None,
              {'x-veriux-clave': 'PR 001'}, datos=png())[0] == 403)
    r, d, _ = api('GET', '/api/ext/lote/vigente', None,
                  {'x-veriux-token': token})
    check('15b La extensión con token sí lee el lote',
          r == 200 and (d.get('lote') or {}).get('lote_id') == lote_c)
    r1, _, _ = api('GET', '/api/lote/vigente', None,
                   {'Origin': 'chrome-extension://abcdefghijklmnop'})
    r2, _, _ = api('GET', '/api/lote/vigente', None,
                   {'Origin': 'https://otro-sitio.example'})
    r3, _, _ = api('GET', '/api/ext/lote/vigente', None,
                   {'Origin': 'chrome-extension://abcdefghijklmnop',
                    'x-veriux-token': token})
    check('15c Origen no permitido en rutas de interfaz local',
          r1 == 403 and r2 == 403 and r3 == 200)

    # ------------------------------------------------ 12 cancelar lote
    r, d, _ = api('POST', '/api/lote/%s/cancelar' % lote_c)
    check('12 Cancelar lote', r == 200 and d.get('estado') == 'CANCELLED')
    r, d, _ = api('POST', '/api/ext/lote/%s/captura' % lote_c, None, {
        'x-veriux-token': token, 'x-veriux-clave': 'PR 001',
        'x-veriux-operacion': 'op-cancelada'}, datos=png())
    check('12b Rechazar captura sobre lote cancelado', r == 409,
          d.get('error', ''))
    r, d, _ = api('POST', '/api/ext/lote/%s/siguiente' % lote_c, None,
                  {'x-veriux-token': token})
    check('12c Rechazar avance sobre lote cancelado', r == 409)

    # ------------------------------------------------ 16 biblioteca intacta
    check('16 Conservar biblioteca existente',
          cuenta('fotos') >= fotos_antes and
          cuenta('asociaciones') >= asoc_antes and
          api('GET', '/api/biblioteca/principales?claves=AC%20010,AZ%20001')[1]
          .get('principales', {}).keys() >= {'AC 010', 'AZ 001'},
          'fotos=%d asoc=%d' % (cuenta('fotos'), cuenta('asociaciones')))
finally:
    try:
        parar(srv)
    except Exception:
        pass

print()
if fallos:
    print('FALLOS (%d): %s' % (len(fallos), ', '.join(fallos)))
    sys.exit(1)
print('QA_LOTE: todo PASS (%d comprobaciones). Sin búsquedas externas, '
      'sin navegador. Windows sin probar: pendiente.' % len(comprobaciones))
