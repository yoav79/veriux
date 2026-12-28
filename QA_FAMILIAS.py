"""Flujo familiar con fotos ficticias y base local temporal."""
import io
import os
import subprocess
import sys
import tempfile
import zipfile

import httpx
from PIL import Image
from playwright.sync_api import sync_playwright

from QA_UI01 import RAIZ, esperar_servidor, puerto_libre


def foto(k):
    b = io.BytesIO()
    Image.new('RGB', (330, 460), (k*13, 50, 200)).save(b, format='PNG')
    return b.getvalue()


def probar(p, c):
    errores, consultas = [], []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('dialog', lambda d: d.accept())
    p.set_default_timeout(6000)

    def brave(route):
        consultas.append(route.request.post_data_json['q'])
        route.fulfill(json={'fotos': [{'thumb':'https://imgs.search.brave.com/demo'}]})

    p.route('**/api/brave/buscar', brave)
    p.route('**/api/imagen?*', lambda r: r.fulfill(body=foto(18), content_type='image/png'))
    p.goto(str(c.base_url))
    claves = p.evaluate("productos.slice(0,16)")
    for j,(k,n) in enumerate(claves):
        h = {'x-veriux-clave': k, 'x-veriux-descripcion': n}
        r = c.post('api/biblioteca/guardar', content=foto(j), headers=h)
        c.post('api/biblioteca/aprobar', json={'clave':k,'foto_id':r.json()['foto']['id']}).raise_for_status()
    p.locator('#tbody .abrirFam').first.wait_for()
    p.click('#modoFam')
    assert p.locator('#listaFam details').count() == 4
    for k, texto in enumerate(('Barrilito','Vision Plus','Magistral','Pin Point')):
        p.locator('#listaFam details').filter(has_text=texto).first.locator('summary').click()
        p.locator('#listaFam details[open]').last.get_by_text('Elegir variantes').click()
        p.fill('#famComun','20')
        p.click('#famAplicar')
        if k != 1:
            p.locator('.famFila input[type=number]').last.fill('23.50')
        p.click('#famCrear')
        p.wait_for_selector('#familiaDlg',state='hidden')
    assert p.evaluate("estado.items.length===4&&clavesBandeja()===16")
    p.click('#ir_fotos')
    p.wait_for_function("estado.items.every(i=>i.composicion)")
    assert not consultas
    p.get_by_text('Ver otras',exact=True).first.click()
    p.locator('.opciones button').first.click()
    p.wait_for_function("!document.getElementById('ir_revision').disabled")
    assert len(consultas)==1 and 'AC 010' not in consultas[0]
    p.get_by_text('Volver a la composición', exact=True).first.click()
    p.get_by_text('Combinar fotos', exact=True).first.click()
    assert p.locator('.componerFam input').count()==4
    p.locator('.componerFam input').first.set_input_files(
        {'name':'test.png','mimeType':'image/png','buffer':foto(17)})
    p.get_by_text('Usar composición', exact=True).click()
    assert p.evaluate('estado.items[0].partes[0].name==="test.png"')
    p.click('#ir_revision')
    p.wait_for_selector('#paso3')
    assert p.locator('#rev_galeria .invalida').count() == 0
    assert len(c.get('api/biblioteca/buscar').json()['resultados'])==16
    p.click('#exportar')
    p.check('#confirmar_todas')
    with p.expect_download() as dl:
        p.get_by_text('Descargar archivo ZIP').click()
    with zipfile.ZipFile(dl.value.path()) as z:
        assert len(z.namelist())==4 and z.testzip() is None
        for f in z.namelist():
            im = Image.open(io.BytesIO(z.read(f)))
            assert im.size == (1080,1920)
            if os.getenv('VERIUX_QA_SALIDA'):
                im.save(os.path.join(os.environ['VERIUX_QA_SALIDA'], f))
    p.click('#cerrar3')
    p.locator('#rev_galeria .pub').first.click()
    p.click('#editar3')
    p.locator('.famFila input[type=number]').first.fill('29')
    p.click('#famCrear')
    p.wait_for_selector('#familiaDlg', state='hidden')
    assert p.evaluate("!estado.items[0].confirmed&&estado.items[0].variantes[0].precio==='29'")
    assert len(c.get('api/familias').json())==4 and 'precio' not in c.get('api/familias').text
    p.reload()
    p.click('#modoFam')
    p.locator('summary').filter(has_text='Guardada').first.wait_for()
    p.locator('#listaFam details').first.locator('summary').click()
    p.locator('#listaFam details').first.locator('button').click()
    assert p.locator('.famFila input[type=number]').first.input_value()==''
    p.click('#famCerrar')
    p.get_by_text('Elegir del catálogo',exact=True).click()
    for k in ('AZ 001','AZ 002'):
        p.locator(f'tr[data-key="{k}"] .sel').check()
    p.get_by_text('Agrupar 2',exact=False).click()
    assert p.locator('#famFilas input:checked').count()==2
    p.click('#famCerrar')
    assert p.evaluate("estado.items.length===2")
    p.evaluate("()=>{for(const k of [0,1,2,3,6])ventana.alternarProducto(productos[k][0],true)}")
    p.get_by_text('Crear familia con mi selección').click()
    p.fill('#famNombre','Familia de prueba')
    p.fill('#famUnidad','Por pieza')
    p.fill('#famComun','25')
    p.click('#famAplicar')
    p.click('#famCrear')
    p.wait_for_selector('#familiaDlg',state='hidden')
    assert p.evaluate('estado.items.length===2&&clavesBandeja()===7&&estado.items.every(i=>i.paginas===2)')
    p.evaluate('''()=>{for(const [k] of productos){
      if(!estado.items.some(i=>i.variantes.some(v=>v.clave===k)))ventana.alternarProducto(k,true)
    }}''')
    assert p.evaluate('estado.items.length===10&&clavesBandeja()===15')
    p.click('#modoFam')
    p.set_viewport_size({'width':390,'height':844})
    p.locator('#listaFam summary').first.click()
    p.locator('#listaFam details[open] button').first.click()
    assert p.evaluate("document.querySelector('#familiaDlg').scrollWidth<=document.querySelector('#familiaDlg').clientWidth")
    assert not errores, errores
    print('PASS cuatro familias, 16 claves, composición, Brave, ZIP, edición, persistencia y división')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as datos:
        puerto = puerto_libre()
        proc = subprocess.Popen([sys.executable,'-m','uvicorn','servidor.app:app','--port',str(puerto),
                                 '--host','127.0.0.1','--log-level','error'], cwd=RAIZ,
                                env=dict(os.environ,VERIUX_DATA_DIR=datos,BRAVE_API_KEY=''))
        try:
            assert esperar_servidor(puerto)
            with sync_playwright() as pw, httpx.Client(base_url=f'http://127.0.0.1:{puerto}/',trust_env=False) as c:
                browser=pw.chromium.launch(executable_path=os.getenv('VERIUX_CHROMIUM'))
                probar(browser.new_page(),c)
                browser.close()
        finally:
            proc.terminate()
            proc.wait(timeout=10)
