"""Una búsqueda anterior solo debe recuperarse al abrir el respaldo a propósito."""
import os
import subprocess
import sys
import tempfile

import httpx
from playwright.sync_api import sync_playwright

from QA_UI01 import RAIZ, esperar_servidor, puerto_libre


def probar():
    puerto = puerto_libre()
    base = f'http://127.0.0.1:{puerto}/'
    with tempfile.TemporaryDirectory() as datos:
        servicio = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'servidor.app:app', '--host', '127.0.0.1',
             '--port', str(puerto), '--log-level', 'error'],
            cwd=RAIZ, env=dict(os.environ, VERIUX_DATA_DIR=datos, BRAVE_API_KEY=''))
        try:
            assert esperar_servidor(puerto)
            with httpx.Client(base_url=base, trust_env=False) as c, sync_playwright() as pw:
                c.post('api/lote/crear', json={'productos': [
                    {'clave': 'TEST 01', 'descripcion': 'Prueba', 'consulta': 'Prueba'}
                ]}).raise_for_status()
                lote = c.get('api/lote/vigente').json()['lote']
                assert lote
                b = pw.chromium.launch(executable_path=os.getenv('VERIUX_CHROMIUM'))
                p = b.new_page()
                p.set_default_timeout(5000)
                urls, errores = [], []
                p.on('request', lambda r: urls.append(r.url))
                p.on('pageerror', lambda e: errores.append(str(e)))
                p.goto(base)
                p.click('#alternarVista')
                p.evaluate('ventana.alternarProducto(productos[0][0],true)')
                assert not p.locator('#verBandeja').count()
                assert not p.locator('#bs_ext,#bs_todas,#bs_repetir,#buscar_una,[data-accion=buscar]').count()
                p.click('#ir_fotos')
                p.wait_for_selector('#mosaico article')
                p.evaluate('ventana.irA(2)')
                p.wait_for_selector('#rev_galeria .pub')
                assert not p.locator('#panel_lote,#panel_buscador').count()
                assert not any(x in u for u in urls for x in ('/api/lote/', '/lote.js', '/buscador.js'))
                assert c.get('api/lote/vigente').json()['lote'] == lote
                p.goto(base+'?respaldo=1')
                p.wait_for_selector('#panel_lote')
                assert p.evaluate('!!window.loteUI && !!window.buscador')
                p.click('#ajustes summary')
                p.get_by_text('Herramientas del buscador anterior', exact=True).click()
                assert p.locator('#bs_ext').is_visible()
                p.goto(base)
                p.click('#alternarVista')
                assert not p.locator('#panel_lote').count()
                assert not errores, errores
                b.close()
                print('PASS flujo habitual aislado y lote recuperado en respaldo')
        finally:
            servicio.terminate()
            servicio.wait(timeout=10)


if __name__ == '__main__':
    probar()
