"""QA en navegador real del popup de la extensión contra el servicio local
(U02C.1-R01B.2B).

Playwright + Chromium sobre el popup real de la extensión (`popup.html` +
`popup.js` served por el propio servicio) hablando con el servicio real
(uvicorn) y su SQLite real, con datos aislados por ejecución. No se simula
ninguna respuesta del backend: la extensión hace sus llamadas de verdad.

Lo único que se suprime es la API del navegador que Chrome no ofrece fuera
de la extensión (`chrome.storage`, `chrome.tabs`): se sustituye por un
doble mínimo que registra las pestañas abiertas. El clic derecho y Google
Imágenes quedan FUERA (prueba manual): aquí la selección llega ya hecha en
`chrome.storage.session`, como la deja el menú contextual.

Uso:  .venv/bin/python QA_EXT_LOTE_UI.py
"""
from __future__ import annotations

import base64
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
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix='veriux_extloteui_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)
fallos = []
comprobaciones = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    comprobaciones.append(nombre)
    if not cond:
        fallos.append(nombre)


def png_bytes(color=(30, 120, 200)) -> bytes:
    b = io.BytesIO()
    Image.new('RGB', (900, 700), color).save(b, 'PNG')
    return b.getvalue()


def puerto_libre():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def arrancar_servidor(puerto):
    entorno = dict(os.environ)
    proceso = subprocess.Popen(
        [str(root / '.venv/bin/python'), '-m', 'uvicorn', 'servidor.app:app',
         '--host', '127.0.0.1', '--port', str(puerto)],
        cwd=str(root), env=entorno,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/api/estado' % puerto,
                                   timeout=1)
            return proceso
        except Exception:
            time.sleep(0.5)
    return proceso


def api(base, metodo, ruta, cuerpo=None, cabeceras=None):
    datos = None
    cab = dict(cabeceras or {})
    if cuerpo is not None:
        if isinstance(cuerpo, (dict, list)):
            datos = json.dumps(cuerpo).encode()
            cab.setdefault('Content-Type', 'application/json')
        else:
            datos = cuerpo
    req = urllib.request.Request(base.rstrip('/') + ruta, data=datos,
                                 headers=cab, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            crudo = r.read().decode()
            try:
                return r.status, json.loads(crudo or '{}')
            except ValueError:
                return r.status, {'crudo': crudo}
    except urllib.error.HTTPError as exc:
        crudo = exc.read().decode()
        try:
            return exc.code, json.loads(crudo or '{}')
        except ValueError:
            return exc.code, {'error': crudo}


DOBLE_CHROME = """
window.__pestanas = [];
window.__navegaciones = [];
const memoria = {local: {}, session: {}};
function leer(almacen, claves) {
  if (claves == null) return Object.assign({}, memoria[almacen]);
  if (Array.isArray(claves)) {
    const salida = {};
    for (const c of claves) if (c in memoria[almacen]) salida[c] = memoria[almacen][c];
    return salida;
  }
  /* chrome.storage.get(clave) devuelve un objeto {clave: valor} */
  const salida = {};
  if (claves in memoria[almacen]) salida[claves] = memoria[almacen][claves];
  return salida;
}
window.chrome = {
  storage: {
    local: {
      get: async (k) => leer('local', k),
      set: async (o) => { Object.assign(memoria.local, o); },
      remove: async (k) => { delete memoria.local[k]; },
    },
    session: {
      get: async (k) => leer('session', k),
      set: async (o) => { Object.assign(memoria.session, o); },
      remove: async (k) => { delete memoria.session[k]; },
    },
  },
  tabs: {
    create: async (o) => {
      window.__pestanas.push(o);
      return {id: 900 + window.__pestanas.length, url: (o && o.url) || ''};
    },
    update: async (id, o) => {
      window.__navegaciones.push({id: id, url: (o && o.url) || ''});
      return {id: id, url: (o && o.url) || ''};
    },
  },
  runtime: {sendMessage: (m, cb) => cb && cb({ok: true})},
  action: {openPopup: async () => {}},
};
try { localStorage.setItem('puerto', '%(puerto)s'); } catch (_) {}
memoria.local.token = '%(token)s';
memoria.session.seleccion = {
  srcUrl: '%(imagen)s',
  pageUrl: 'https://www.google.com/search?tbm=isch&q=producto+1',
  tabId: 901,
  opId: 'op-qa-ui-1',
  momento: Date.now(),
};
"""


def main():
    puerto = puerto_libre()
    servidor = arrancar_servidor(puerto)
    base = 'http://127.0.0.1:%d' % puerto
    errores_consola = []
    try:
        # ---------------- el lote lo crea la interfaz local
        productos = [{'clave': 'AC %03d' % i, 'descripcion': 'Producto %d' % i,
                      'consulta': 'producto %d' % i} for i in range(1, 11)]
        r, d = api(base, 'POST', '/api/lote/crear', {'productos': productos})
        lote_id = d.get('lote_id', '')
        api(base, 'POST', '/api/lote/%s/iniciar' % lote_id)
        token = api(base, 'GET', '/api/ext/token-visible')[1].get('token', '')

        popup_html = (root / 'extension-chrome' / 'popup.html').read_text(
            encoding='utf-8')
        imagen = 'data:image/png;base64,' + base64.b64encode(
            png_bytes()).decode()

        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pagina = navegador.new_page()
            pagina.on('console', lambda m: errores_consola.append(m.text)
                      if m.type == 'error' else None)
            pagina.on('pageerror', lambda e: errores_consola.append(str(e)))
            pagina.add_init_script(DOBLE_CHROME % {
                'puerto': puerto, 'token': token, 'imagen': imagen})
            # el documento del popup se sirve desde el propio servicio (mismo
            # origen): popup.js lo sirve el servicio real
            pagina.route('**/popup.html', lambda r: r.fulfill(
                status=200, content_type='text/html', body=popup_html))
            pagina.route('**/popup.css', lambda r: r.fulfill(
                status=200, content_type='text/css', body=''))
            pagina.route('**/favicon.ico', lambda r: r.fulfill(
                status=200, content_type='image/png', body=''))
            pagina.route('**/icons/*', lambda r: r.fulfill(
                status=200, content_type='image/png', body=''))
            pagina.goto(base + '/popup.html')
            pagina.wait_for_timeout(1200)

            # ---------------- 01 recupera el lote vigente
            actual = pagina.inner_text('#lote_actual')
            progreso = pagina.inner_text('#lote_progreso')
            check('01 La extensión recupera el lote vigente al abrirse',
                  'AC 001' in actual and '0 de 10' in progreso,
                  '%s | %s' % (actual, progreso))

            # ---------------- 02 muestra la fotografía seleccionada
            visible = pagina.locator('#seleccion_vista').is_visible()
            info = pagina.inner_text('#sel_info')
            check('02 Muestra la fotografía elegida con clic derecho',
                  visible and '900×700' in info, info)

            # ---------------- 03 la confirmación humana es obligatoria
            deshabilitado = pagina.locator('#btn_capturar').is_disabled()
            r, d = api(base, 'GET', '/api/ext/lote/%s/resumen' % lote_id,
                       cabeceras={'x-veriux-token': token})
            check('03 No se puede guardar sin confirmación humana',
                  deshabilitado and d.get('capturados') == 0,
                  'capturados=%s' % d.get('capturados'))

            # ---------------- 04 abre Google Imágenes del producto actual
            pagina.click('#btn_buscar')
            pagina.wait_for_timeout(900)
            pestanas = pagina.evaluate('() => window.__pestanas')
            navegaciones = pagina.evaluate('() => window.__navegaciones')
            urls = [p.get('url', '') for p in pestanas] + \
                   [n.get('url', '') for n in navegaciones]
            r, d = api(base, 'GET', '/api/ext/lote/%s/resumen' % lote_id,
                       cabeceras={'x-veriux-token': token})
            check('04 Chrome abre Google Imágenes para el producto actual',
                  any('google.com/search' in u and 'producto%201' in u
                      for u in urls) and d.get('en_busqueda') == 1,
                  str(urls)[:120])

            # ---------------- 05 confirma y guarda la fotografía
            pagina.click('#btn_confirmar')
            pagina.wait_for_timeout(300)
            pagina.click('#btn_capturar')
            pagina.wait_for_timeout(1500)
            r, d = api(base, 'GET', '/api/ext/lote/%s' % lote_id,
                       cabeceras={'x-veriux-token': token})
            capturado = [p for p in (d.get('productos') or [])
                         if p.get('clave') == 'AC 001']
            check('05 La fotografía guardada marca el producto como CAPTURED',
                  capturado and capturado[0].get('estado') == 'CAPTURED',
                  capturado[0].get('estado') if capturado else '')

            r, d = api(base, 'GET', '/api/biblioteca/buscar?filtro=pendientes')
            pendientes = d.get('resultados') or []
            check('06 La fotografía queda pendiente de aprobación humana',
                  any(x.get('clave') == 'AC 001' and x.get('aprobada') is False
                      for x in pendientes),
                  str(len(pendientes)))

            # ---------------- 07 avanza solo al siguiente producto
            pestanas = pagina.evaluate('() => window.__pestanas')
            navegaciones = pagina.evaluate('() => window.__navegaciones')
            urls = [p.get('url', '') for p in pestanas] + \
                   [n.get('url', '') for n in navegaciones]
            actual = pagina.inner_text('#lote_actual')
            progreso = pagina.inner_text('#lote_progreso')
            check('07 Avanza automáticamente al siguiente producto',
                  any('producto%202' in u for u in urls) and
                  'AC 002' in actual and '1 de 10' in progreso,
                  '%s | %s' % (actual, progreso))

            # ---------------- 08 la consola queda limpia
            check('08 La consola del popup no reporta errores',
                  not errores_consola, '; '.join(errores_consola)[:160])

            # ---------------- 09 Veriux refleja el avance y la foto
            veriux = navegador.new_page()
            veriux.goto(base + '/')
            veriux.wait_for_selector('#panel_lote:not([hidden])', timeout=15000)
            veriux.wait_for_timeout(700)
            capturadas = veriux.inner_text('#lote_capturadas')
            lista = veriux.inner_text('#lote_lista')
            revisar = veriux.locator('#lote_lista button:has-text("Revisar")')
            check('09 Veriux refleja el progreso y las fotografías recibidas',
                  capturadas == '1' and 'Fotografía recibida' in lista and
                  revisar.count() >= 1,
                  'capturadas=%s' % capturadas)
            veriux.close()

            # ---------------- 10 la captura individual sigue viva
            api(base, 'POST', '/api/lote/%s/cancelar' % lote_id)
            pagina.reload()
            pagina.wait_for_timeout(1200)
            pagina.fill('#ind_producto', 'AC 555')
            pagina.click('#btn_guardar')
            pagina.wait_for_timeout(1200)
            r, d = api(base, 'GET', '/api/biblioteca/buscar?clave=AC%20555')
            filas = d.get('resultados') or []
            check('10 La captura individual (fuera del lote) sigue guardando',
                  r == 200 and len(filas) == 1 and
                  filas[0].get('aprobada') is False,
                  str(len(filas)))

            navegador.close()
    finally:
        servidor.terminate()
        try:
            servidor.kill()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    if fallos:
        print('FALLOS (%d): %s' % (len(fallos), ', '.join(fallos)))
        sys.exit(1)
    print('QA_EXT_LOTE_UI: todo PASS (%d comprobaciones en navegador real '
          'contra el servicio real). Pendientes de prueba manual: Chrome con '
          'la extensión cargada, menú contextual nativo, Google Imágenes y '
          'Windows.' % len(comprobaciones))


if __name__ == '__main__':
    main()
