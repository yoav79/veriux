"""Prueba aislada en Chromium. Simula la interfaz Wi-Fi y el selector de directorio."""
import base64
import io
import os
import tempfile
import threading
import zipfile
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

import httpx
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright

from QA_UI01 import puerto_libre, esperar_servidor


def prueba():
    from servidor import entrega
    from servidor.app import app
    puerto = puerto_libre()
    base = f'http://127.0.0.1:{puerto}'
    servidor = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=puerto, log_level='error'))
    assert entrega.privada('192.168.1.10') and not entrega.privada('8.8.8.8')
    with patch.object(entrega, 'interfaz', lambda: '127.0.0.1'), patch.object(entrega, 'privada', lambda ip: ip == '127.0.0.1'):
        hilo = threading.Thread(target=servidor.run, daemon=True)
        hilo.start()
        try:
            assert esperar_servidor(puerto)
            with sync_playwright() as pw, httpx.Client(trust_env=False) as cliente:
                assert cliente.post(base+'/api/entrega').status_code == 403
                assert cliente.post(base+'/api/entrega', headers={'x-veriux':'entrega'}, content=b'basura').status_code == 400
                b = pw.chromium.launch(executable_path=os.getenv('VERIUX_CHROMIUM'))
                p = b.new_page(viewport={'width':1360, 'height':1000})
                p.set_default_timeout(10000)
                errores = []
                p.on('pageerror', lambda e: errores.append(str(e)))
                p.goto(base)
                p.wait_for_function('logo.naturalWidth>0')
                p.evaluate("""async()=>{
                  for(let k=0;k<10;k++){
                    ventana.alternarProducto(productos[k][0],true)
                    const i=ventana.estado.items[k]
                    await i.recuperando
                    const c=document.createElement('canvas')
                    c.width=c.height=300
                    const ctx=c.getContext('2d')
                    ctx.fillStyle='hsl('+k*30+' 80% 44%)'
                    ctx.fillRect(50,30,200,240)
                    Object.assign(i,{name:'Producto '+(k+1),price:'23',unit:'Pieza',photo:{src:c,w:300,h:300}})
                  }
                  ventana.irA(2)
                  window.guardados={}
                  window.showDirectoryPicker=async()=>({
                    name:'Prueba',getDirectoryHandle:async()=>({
                      getFileHandle:async key=>({createWritable:async()=>({
                        write:async file=>guardados[key]=file,close:async()=>{}
                      })})
                    })
                  })
                }""")
                assert p.locator('#rev_galeria button').count() == 10
                assert p.evaluate("estado.items.map(i=>i.plantilla).join('')") == "ABCABCABCA"
                assert p.evaluate("new Set([...document.querySelectorAll('#rev_galeria button')].map(b=>b.offsetTop)).size") == 2
                p.click('#exportar')
                zipbtn = p.get_by_text('Descargar archivo ZIP')
                assert zipbtn.is_disabled()
                p.check('#confirmar_todas')
                with p.expect_download() as dl:
                    zipbtn.click()
                with zipfile.ZipFile(dl.value.path()) as z:
                    assert len(z.namelist()) == 10 and z.testzip() is None
                    files = {k:z.read(k) for k in z.namelist()}
                    assert all(Image.open(io.BytesIO(x)).size == (1080,1920) for x in files.values())
                p.get_by_text('Guardar en una carpeta').click()
                p.wait_for_function('Object.keys(guardados).length===10')
                sizes = p.evaluate('Object.values(guardados).map(f=>f.size)')
                assert sizes == list(map(len,files.values()))
                for k,contenido in files.items():
                    encoded = p.evaluate('''key=>new Promise(resolve=>{
                      const reader=new FileReader()
                      reader.onload=()=>resolve(reader.result.split(',')[1])
                      reader.readAsDataURL(guardados[key])
                    })''',k)
                    assert base64.b64decode(encoded) == contenido
                p.set_viewport_size({'width':390,'height':844})
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
                p.set_viewport_size({'width':1360,'height':1000})
                p.click('#cerrar3')
                p.click('#movil3')
                p.get_by_text('Escanear código QR').click()
                url = p.locator('#links3 a').get_attribute('href')
                png = base64.b64decode(p.locator('#contenido3 img').get_attribute('src').split(',')[1])
                try:
                    import zxingcpp
                except ImportError:
                    print('Sin zxing-cpp, decodificación QR pendiente')
                else:
                    assert zxingcpp.read_barcode(Image.open(io.BytesIO(png)).convert('RGB')).text == url
                    print('PASS QR decodificado')
                assert cliente.get(url).status_code == 200
                assert cliente.get(url+'api/estado').status_code == 404
                assert cliente.get(url.split('/')[0]+'//'+url.split('/')[2]+'/').status_code == 404
                with zipfile.ZipFile(io.BytesIO(cliente.get(url+'Veriux.zip').content)) as z:
                    for k,contenido in files.items():
                        assert cliente.get(url+k).content == z.read(k) == contenido
                p.click('#revocar3')
                p.get_by_text('Enlace desactivado.',exact=False).wait_for()
                try:
                    assert cliente.get(url).status_code != 200
                except httpx.ConnectError:
                    pass
                p.click('#cerrar3')
                p.click('#movil3')
                p.get_by_text('Compartir por WhatsApp').click()
                p.get_by_text('Crear enlace para WhatsApp',exact=False).click()
                destino = urlparse(p.locator('#links3 a').first.get_attribute('href'))
                assert destino.hostname == 'wa.me'
                assert p.locator('#links3 a').last.get_attribute('href') in parse_qs(destino.query)['text'][0]
                p.click('#cerrar3')
                p.click('#detener3')
                p.wait_for_selector('#detener3', state='hidden')
                p.evaluate('''()=>{
                  navigator.canShare=()=>true
                  navigator.share=async({files})=>{window.enviados=files.length}
                }''')
                p.click('#movil3')
                p.get_by_text('Compartir por WhatsApp').click()
                p.get_by_text('Compartir imágenes',exact=False).click()
                assert p.evaluate('window.enviados') == 10
                p.click('#cerrar3')
                p.locator('#rev_galeria button').first.click()
                p.click('#editar3')
                p.fill('#precio','45')
                p.click('#cerrar')
                assert not p.evaluate('estado.items[0].confirmed')
                assert not errores, errores
                print('PASS galería, ZIP, carpeta simulada, descarga móvil, revocación, WhatsApp y edición')
                b.close()
        finally:
            entrega.caducar(entrega.vigente)
            servidor.should_exit = True
            hilo.join(4)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, VERIUX_DATA_DIR=d, BRAVE_API_KEY=''):
        prueba()
