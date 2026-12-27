# -*- coding: utf-8 -*-
"""QA de la interfaz web de la sesión persistente de búsqueda (U02C.1-R01B.2A).

Navegador real (Playwright + Chromium) y servidor real (uvicorn) con
directorio de datos temporal aislado. No simula respuestas del backend:
para provocar capturas externas usa los endpoints reales de la extensión
con una credencial temporal de QA. No depende de Google Imágenes.

Requiere: .venv con playwright y chromium.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
tmp = Path(tempfile.mkdtemp(prefix='veriux_loteui_'))
os.environ['VERIUX_DATA_DIR'] = str(tmp)
fallos = []
comprobaciones = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    comprobaciones.append(nombre)
    if not cond:
        fallos.append(nombre)


def png(color=(30, 120, 200)) -> bytes:
    b = BytesIO()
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
            urllib.request.urlopen('http://127.0.0.1:%d/api/estado' % puerto, timeout=1)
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


def main():
    puerto = puerto_libre()
    servidor = arrancar_servidor(puerto)
    base = 'http://127.0.0.1:%d/' % puerto
    errores_consola = []
    dialogos = []
    modo_dialogo = {'accion': 'accept'}

    def on_dialog(dialogo):
        dialogos.append(dialogo.message)
        if modo_dialogo['accion'] == 'dismiss':
            dialogo.dismiss()
        else:
            dialogo.accept()

    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            pagina = navegador.new_page(viewport={'width': 1280, 'height': 950})
            pagina.on('console', lambda m: errores_consola.append(m.text)
                      if m.type == 'error' else None)
            pagina.on('pageerror', lambda e: errores_consola.append(str(e)))
            pagina.on('dialog', on_dialog)
            pagina.goto(base)
            pagina.wait_for_function(
                "() => document.querySelectorAll('#sku option').length > 0")

            def agregar(indice, nombre='Producto de prueba'):
                pagina.select_option('#sku', str(indice))
                pagina.wait_for_timeout(150)
                pagina.fill('#nombre', nombre)
                pagina.fill('#precio', '25.00')
                pagina.fill('#unidad', 'Por pieza')
                pagina.click('#agregar')
                pagina.wait_for_timeout(150)

            def texto(sel):
                return pagina.locator(sel).inner_text()

            def etiqueta_productos():
                return pagina.locator('#lote_lista .estado-bs').all_inner_texts()

            # ------------------------------------------------ 01 bandeja vacía
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(500)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('01 Bandeja vacía: avisa y no crea lote',
                  'bandeja está vacía' in texto('#lote_mensaje').lower()
                  and d.get('lote') is None,
                  texto('#lote_mensaje'))

            # ------------------------------------------------ 02 crear lote
            agregar(0, 'Pasta de prueba')
            agregar(1, 'Marcatexto de prueba')
            pagina.click('#bs_ext')
            pagina.wait_for_selector('#panel_lote:not([hidden])')
            pagina.wait_for_timeout(500)
            r, d = api(base, 'GET', '/api/lote/vigente')
            lote = d.get('lote') or {}
            productos = lote.get('productos') or []
            sin_comercial = all('precio' not in p and 'costo' not in p
                                for p in productos)
            check('02 Crear lote desde la interfaz',
                  texto('#lote_total') == '2' and len(productos) == 2
                  and sin_comercial
                  and [p['clave'] for p in productos] == ['AC 010', 'AC 011'],
                  'total=%s productos=%d' % (texto('#lote_total'), len(productos)))

            # ------------------------------------------------ 05 sin duplicar
            id_antes = lote.get('lote_id')
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(800)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('05 No se crea un segundo lote',
                  (d.get('lote') or {}).get('lote_id') == id_antes,
                  'id=%s' % (d.get('lote') or {}).get('lote_id'))

            # ------------------------------------------------ 04 recuperar vigente
            otra = navegador.new_page(viewport={'width': 1280, 'height': 950})
            otra.goto(base)
            otra.wait_for_selector('#panel_lote:not([hidden])', timeout=15000)
            otra.wait_for_timeout(700)
            check('04 Recupera el lote vigente al abrir Veriux',
                  otra.locator('#lote_total').inner_text() == '2'
                  and 'recuperó su avance' in otra.locator('#lote_mensaje').inner_text(),
                  otra.locator('#lote_mensaje').inner_text())
            otra.close()

            # ------------------------------------------------ 13 recargar
            pagina.reload()
            pagina.wait_for_selector('#panel_lote:not([hidden])', timeout=15000)
            pagina.wait_for_timeout(700)
            check('13 Recupera el lote después de recargar la página',
                  texto('#lote_total') == '2', texto('#lote_estado'))
            # la bandeja vive en memoria: al recargar hay que reponerla
            agregar(0, 'Pasta de prueba')
            agregar(1, 'Marcatexto de prueba')

            # ------------------------------------------------ 06 iniciar
            pagina.click('#lote_iniciar')
            pagina.wait_for_timeout(800)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('06 Iniciar búsqueda',
                  (d.get('lote') or {}).get('estado') == 'ACTIVE'
                  and texto('#lote_estado') == 'Búsqueda en curso',
                  texto('#lote_estado'))

            # ------------------------------------------------ 07 pausar
            pagina.click('#lote_pausar')
            pagina.wait_for_timeout(800)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('07 Pausar búsqueda',
                  (d.get('lote') or {}).get('estado') == 'PAUSED'
                  and texto('#lote_estado') == 'Búsqueda pausada',
                  texto('#lote_estado'))

            # ------------------------------------------------ 08 continuar
            pagina.click('#lote_continuar')
            pagina.wait_for_timeout(800)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('08 Continuar búsqueda',
                  (d.get('lote') or {}).get('estado') == 'ACTIVE'
                  and texto('#lote_estado') == 'Búsqueda en curso',
                  texto('#lote_estado'))

            # ------------------------------------------------ 11 y 12 avance real
            token = api(base, 'GET', '/api/ext/token-visible')[1].get('token', '')
            r, d = api(base, 'POST', '/api/ext/lote/%s/siguiente' % id_antes,
                       None, {'x-veriux-token': token})
            clave = (d.get('producto') or {}).get('clave', '')
            r, d = api(base, 'POST', '/api/ext/lote/%s/captura' % id_antes, png(),
                       {'x-veriux-token': token, 'x-veriux-clave': clave,
                        'x-veriux-operacion': 'qa-op-1',
                        'x-veriux-nombre': 'qa.png'})
            captura_ok = r == 200
            foto_capturada = d.get('foto_id', '')
            pagina.wait_for_timeout(4500)     # el panel consulta cada 3 s
            etiquetas = etiqueta_productos()
            check('11 Fotografía capturada se muestra pendiente de aprobación',
                  captura_ok and 'Fotografía recibida' in etiquetas
                  and texto('#lote_capturadas') == '1',
                  'captura=%s etiquetas=%s' % (captura_ok, etiquetas))
            r, d = api(base, 'GET', '/api/biblioteca/buscar?filtro=pendientes')
            pendientes = d.get('resultados') or []
            check('11b La fotografía capturada queda pendiente de aprobación',
                  any(p.get('clave') == clave for p in pendientes)
                  and not any(p.get('clave') == clave and p.get('aprobada')
                              for p in pendientes),
                  'clave=%s pendientes=%d' % (clave, len(pendientes)))
            pagina.click('#lote_lista button:has-text("Revisar fotografía")')
            pagina.wait_for_timeout(1200)
            fuentes = pagina.locator('#bib_resultados .rs-fuente').all_inner_texts()
            check('11c Se puede revisar la fotografía pendiente desde el panel',
                  pagina.locator('#bib_filtro').input_value() == 'pendientes'
                  and any('Pendiente' in f for f in fuentes),
                  str(fuentes[:2]))
            r, d = api(base, 'GET', '/api/lote/%s/resumen' % id_antes)
            check('12 El progreso se actualiza desde el servidor',
                  d.get('capturados') == 1 and texto('#lote_capturadas') == '1'
                  and texto('#lote_avance') != '0%',
                  'avance=%s capturadas=%s' % (texto('#lote_avance'),
                                              texto('#lote_capturadas')))

            # ------------------------------------------------ 19 bandeja distinta
            agregar(2, 'Producto distinto')
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(900)
            opciones = pagina.locator('#lote_decision button').count()
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('19 La bandeja cambió: se ofrecen las tres opciones',
                  pagina.locator('#lote_decision').is_visible() and opciones == 3
                  and (d.get('lote') or {}).get('lote_id') == id_antes,
                  'opciones=%d' % opciones)

            # ------------------------------------------------ 09 cancelar
            modo_dialogo['accion'] = 'dismiss'
            pagina.click('#lote_cancelar')
            pagina.wait_for_timeout(900)
            r, d = api(base, 'GET', '/api/lote/vigente')
            sigue = (d.get('lote') or {}).get('estado')
            modo_dialogo['accion'] = 'accept'
            pagina.click('#lote_cancelar')
            pagina.wait_for_timeout(1200)
            r, d = api(base, 'GET', '/api/lote/vigente')
            check('09 Cancelar con confirmación',
                  sigue != 'CANCELLED' and d.get('lote') is None
                  and texto('#lote_estado') == 'Búsqueda cancelada',
                  'antes=%s ahora=%s' % (sigue, d.get('lote')))

            # ------------------------------------------------ 03 lote de 10
            for i in range(3, 10):
                agregar(i, 'Producto %d' % i)
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(1200)
            r, d = api(base, 'GET', '/api/lote/vigente')
            lote10 = d.get('lote') or {}
            check('03 Crear lote de 10 productos',
                  len(lote10.get('productos') or []) == 10
                  and texto('#lote_total') == '10',
                  'productos=%d' % len(lote10.get('productos') or []))

            # ------------------------------------------------ 16 foto manual
            manual = tmp / 'manual.png'
            manual.write_bytes(png((200, 40, 40)))
            pagina.select_option('#sku', '0')       # AC 010, ya en la bandeja
            pagina.wait_for_timeout(1200)
            pagina.set_input_files('#foto', str(manual))
            pagina.wait_for_timeout(1500)
            antes = pagina.evaluate(
                "() => {const d=window.ventana.estado.items.find(i=>i.key==='AC 010');"
                " return d && d.photo ? d.photo.name : ''}")

            # ------------------------------------------------ 10 reutilizado
            api(base, 'POST', '/api/biblioteca/aprobar',
                {'foto_id': foto_capturada, 'clave': clave})
            r, d = api(base, 'GET', '/api/biblioteca/principales?claves=AC%20010')
            tiene_principal = bool((d.get('principales') or {}).get('AC 010'))

            # se cancela el lote de 10 y se crea otro con la misma bandeja
            pagina.click('#lote_cancelar')
            pagina.wait_for_timeout(1000)
            modo_dialogo['accion'] = 'dismiss'    # no reemplaza la foto manual
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(2500)
            modo_dialogo['accion'] = 'accept'
            r, d = api(base, 'GET', '/api/lote/vigente')
            lote2 = d.get('lote') or {}
            reutilizados = [p for p in (lote2.get('productos') or [])
                            if p.get('estado') == 'REUSED']
            etiquetas = etiqueta_productos()
            check('10 Los productos con fotografía aprobada se muestran como reutilizados',
                  tiene_principal and len(reutilizados) == 1
                  and 'Fotografía recuperada' in etiquetas,
                  'reutilizados=%d etiquetas=%s' % (len(reutilizados), etiquetas[:3]))
            despues = pagina.evaluate(
                "() => {const d=window.ventana.estado.items.find(i=>i.key==='AC 010');"
                " return d && d.photo ? d.photo.name : ''}")
            check('16 No se sobrescribe la fotografía puesta a mano sin confirmación',
                  bool(antes) and antes == despues,
                  'antes=%s despues=%s' % (antes, despues))

            # ------------------------------------------------ 15 conexión
            pagina.click('#lote_iniciar')
            pagina.wait_for_timeout(800)
            servidor.terminate()
            servidor.wait(timeout=10)
            pagina.wait_for_timeout(4500)
            mensaje_sin_servicio = texto('#lote_mensaje')
            conserva = texto('#lote_total') != '0'
            servidor = arrancar_servidor(puerto)
            pagina.wait_for_timeout(5000)
            check('15 Pierde y recupera la conexión sin perder el estado',
                  'No se pudo' in mensaje_sin_servicio and conserva
                  and texto('#lote_total') != '0'
                  and 'recuperada' in texto('#lote_mensaje'),
                  mensaje_sin_servicio + ' / ' + texto('#lote_mensaje'))

            # ------------------------------------------------ 14 todo reutilizado
            for idx in range(10):
                k = pagina.evaluate(
                    "(i) => window.ventana.estado.items[i]"
                    " ? window.ventana.estado.items[i].key : ''", idx)
                if not k:
                    continue
                r, d = api(base, 'GET',
                           '/api/biblioteca/principales?claves=' + k.replace(' ', '%20'))
                if (d.get('principales') or {}).get(k):
                    continue
                r, d = api(base, 'POST', '/api/biblioteca/guardar',
                           png((10 + idx, 120, 40 + idx)),
                           {'x-veriux-clave': k, 'x-veriux-descripcion': 'Producto',
                            'x-veriux-nombre': 'qa%d.png' % idx})
                fid = (d.get('foto') or {}).get('id', '')
                api(base, 'POST', '/api/biblioteca/aprobar',
                    {'foto_id': fid, 'clave': k})
            pagina.click('#lote_cancelar')
            pagina.wait_for_timeout(1000)
            pagina.click('#bs_ext')
            pagina.wait_for_timeout(2000)
            id_final = pagina.get_attribute('#panel_lote', 'data-lote-id')
            r, d = api(base, 'GET', '/api/lote/%s' % id_final)
            lote3 = d or {}
            todos = lote3.get('productos') or []
            etiquetas = etiqueta_productos()
            check('14 Lote totalmente reutilizado: termina sin buscar',
                  bool(todos) and all(p.get('estado') == 'REUSED' for p in todos)
                  and lote3.get('estado') == 'COMPLETED'
                  and texto('#lote_avance') == '100%'
                  and etiquetas.count('Fotografía recuperada') == len(todos),
                  'estado=%s avance=%s etiquetas=%d' % (
                      lote3.get('estado'), texto('#lote_avance'),
                      etiquetas.count('Fotografía recuperada')))

            # ------------------------------------------------ 18 regresión bandeja
            pagina.reload()
            pagina.wait_for_selector('#sku')
            pagina.wait_for_timeout(500)
            agregar(11, 'Regresión 11')
            pagina.set_input_files('#foto', str(manual))
            pagina.wait_for_timeout(1800)
            pagina.check('#ok')
            pagina.wait_for_timeout(300)
            with pagina.expect_download(timeout=20000) as info:
                pagina.click('#descargar')
            descarga = info.value
            check('18 Regresión de bandeja y descarga individual',
                  pagina.locator('#tarjetas .tarjeta').count() >= 1
                  and descarga.suggested_filename.endswith('.png'),
                  'archivo=%s tarjetas=%d' % (
                      descarga.suggested_filename,
                      pagina.locator('#tarjetas .tarjeta').count()))

            # ------------------------------------------------ 17 consola
            ruido = ('ERR_CONNECTION_REFUSED', 'Failed to load resource', 'net::ERR')
            reales = [e for e in errores_consola if not any(x in e for x in ruido)]
            check('17 Consola del navegador sin errores',
                  not reales, '; '.join(reales[:3]))

            navegador.close()
    finally:
        try:
            servidor.terminate()
            servidor.wait(timeout=10)
        except Exception:
            pass

    print()
    print('QA_LOTE_UI: %d/%d comprobaciones PASS. Datos temporales: %s'
          % (len(comprobaciones) - len(fallos), len(comprobaciones), tmp))
    if fallos:
        print('FALLaron: %s' % ', '.join(fallos))
        sys.exit(1)
    print('Sin búsquedas externas. Windows sin probar: pendiente.')


if __name__ == '__main__':
    main()
