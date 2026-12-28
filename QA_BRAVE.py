"""Ejecutar como proceso independiente. Sin búsquedas reales ni credenciales."""
import io
import os
import tempfile
import threading
from unittest.mock import patch

import httpx
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright

from QA_UI01 import puerto_libre, esperar_servidor


def prueba():
    from servidor import brave, seguridad
    from servidor.app import app
    from configurar_brave import guardar
    guardar("simulada")
    llamadas = []

    async def consultar(q, token):
        assert token == 'simulada'
        llamadas.append(q)
        fotos = [{"thumbnail": {"src": f"https://imgs.search.brave.com/{k}"},
                  "url": "https://ejemplo.invalid"} for k in range(12)]
        return httpx.Response(200, json={"results": fotos}, request=httpx.Request("GET", brave.URL))

    async def descargar(url):
        buf = io.BytesIO()
        Image.new("RGB", (720, 720), "red" if url.endswith("/0") else "blue").save(buf, "PNG")
        return buf.getvalue(), "image/png", url

    puerto = puerto_libre()
    base = f"http://127.0.0.1:{puerto}"
    servicio = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=puerto, log_level="error"))
    with patch.object(brave, 'consultar', consultar), patch.object(seguridad, 'descargar', descargar):
        hilo = threading.Thread(target=servicio.run, daemon=True)
        hilo.start()
        try:
            assert esperar_servidor(puerto)
            assert httpx.post(base+'/api/brave/buscar', json={'q':'x'},trust_env=False).status_code == 403
            with sync_playwright() as pw:
                b = pw.chromium.launch(executable_path=os.getenv("VERIUX_CHROMIUM"))
                p = b.new_page()
                p.set_default_timeout(8000)
                errores = []
                p.on("pageerror", lambda e: errores.append(str(e)))
                p.goto(base)
                p.click('#alternarVista')
                p.evaluate("""()=>{for(let k=0;k<10;k++){
                  productos[k][1]='Artículo de prueba '+k
                  ventana.alternarProducto(productos[k][0],true)
                }}""")
                p.click('#ir_fotos')
                p.wait_for_function("document.querySelectorAll('#mosaico article').length===10 && !document.querySelector('#ir_revision').disabled", timeout=25000)
                assert len(llamadas) == 10 and all(q.startswith('Artículo de prueba') for q in llamadas)
                assert not httpx.get(base+'/api/biblioteca/buscar',trust_env=False).json()['resultados']
                p.get_by_text('Ver otras', exact=True).first.click()
                assert p.locator('.opciones img').count() == 12
                p.locator('.opciones button').nth(1).click()
                p.wait_for_function("document.querySelector('#mosaico canvas').getContext('2d').getImageData(0,0,1,1).data[2]===255")
                p.get_by_text('Correcta', exact=True).first.click()
                p.wait_for_selector('#mosaico .listo')
                p.click('#ir_revision')
                p.wait_for_selector('#paso3')
                assert p.evaluate('ventana.estado.items.every(i=>i.photo&&!i.confirmed)')
                p.reload()
                p.click('#alternarVista')
                p.evaluate('ventana.alternarProducto(productos[0][0],true)')
                p.wait_for_function('!!ventana.estado.items[0].photo')
                p.click('#ir_fotos')
                p.wait_for_selector('#paso3')
                assert len(llamadas) == 10 and not errores, errores
                b.close()
                print("PASS 10 fotos, alternativas, aprobación individual y conjunta, recuperación")
        finally:
            servicio.should_exit = True
            hilo.join(4)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, VERIUX_DATA_DIR=carpeta, BRAVE_API_KEY=''):
        prueba()
