# -*- coding: utf-8 -*-
"""QA enfocado del flujo de tres pantallas (UI-01).

Navegador real (Playwright + Chromium) y servidor real (uvicorn) con
directorio de datos temporal aislado. No simula respuestas del backend.

Cubre: paso 1 (búsqueda con acentos, selección, precio por clave),
paso 2 (fotografías pendientes, subida real, bandeja estable al navegar)
y paso 3 (galería, plantillas A/B/C, agrupación, confirmación y tres
publicaciones de muestra, una por plantilla).

Requiere: .venv con playwright y chromium.
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent
SALIDA = Path(os.environ.get('VERIUX_QA_SALIDA') or tempfile.mkdtemp(prefix='veriux-salida-'))
FALLOS = []


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), nombre, detalle)
    if not cond:
        FALLOS.append(nombre)


def puerto_libre():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def esperar_servidor(puerto):
    for _ in range(120):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/api/estado' % puerto, timeout=1):
                return True
        except Exception:
            time.sleep(0.25)
    return False


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    temporal = Path(tempfile.mkdtemp(prefix='veriux-ui01-'))
    puerto = puerto_libre()
    entorno = dict(os.environ, BRAVE_API_KEY='')
    entorno['VERIUX_DATA_DIR'] = str(temporal / 'datos')
    entorno['VERIUX_NO_ABRIR'] = '1'
    servidor = subprocess.Popen(
        [sys.executable, '-m', 'uvicorn', 'servidor.app:app',
         '--host', '127.0.0.1', '--port', str(puerto)],
        cwd=str(RAIZ), env=entorno,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not esperar_servidor(puerto):
            print('FAIL el servicio local no respondió')
            return 1
        return probar(puerto, temporal)
    finally:
        servidor.terminate()
        try:
            servidor.wait(timeout=10)
        except Exception:
            servidor.kill()
        shutil.rmtree(temporal, ignore_errors=True)


def imagenes_de_prueba(destino):
    """Usar fotos por clave si están disponibles. Sin ellas, controles de color explícitos."""
    destino.mkdir(parents=True, exist_ok=True)
    carpeta = os.environ.get('VERIUX_QA_FOTOS')
    rutas = []
    for clave, color in zip(('AC 010', 'AZ 111', 'AZ 002', 'AZ 003'), ('black', 'red', 'orange', 'pink')):
        if carpeta:
            ruta = Path(carpeta) / (clave + '.jpg')
        else:
            ruta = destino / (clave + '.png')
            Image.new('RGB', (300, 420), color).save(ruta)
        rutas.append(ruta)
    return rutas


def probar(puerto, temporal):
    base = 'http://127.0.0.1:%d/' % puerto
    fotos = imagenes_de_prueba(temporal / 'fotos')
    errores = []
    with sync_playwright() as p:
        navegador = p.chromium.launch(executable_path=os.environ.get('VERIUX_CHROMIUM'))
        pagina = navegador.new_page(viewport={'width': 1360, 'height': 1000})
        pagina.on('console', lambda m: errores.append(m.text[:200]) if m.type == 'error' else None)
        pagina.on('pageerror', lambda e: errores.append(str(e)[:300]))
        pagina.on('dialog', lambda d: d.accept())
        pagina.goto(base)
        pagina.click('#alternarVista')
        pagina.wait_for_timeout(900)

        # ---------------------------------------------------------- paso 1
        filas = pagina.locator('#tbody tr')
        check('01 Paso 1 muestra el catálogo cargado (18 claves)',
              filas.count() == 18, 'filas=%d' % filas.count())
        nota = pagina.locator('#nota_datos').inner_text().lower()
        check('02 El catálogo declara el faltante de existencias e importación',
              'no incluye existencias' in nota and 'publicar' in nota)

        # búsqueda con acentos: "pín point" debe encontrar "PIN POINT"
        pagina.fill('#q', 'pín point')
        pagina.wait_for_timeout(200)
        visibles = pagina.locator('#tbody tr:visible')
        check('03 La búsqueda ignora acentos y encuentra por nombre',
              visibles.count() >= 3, 'visibles=%d' % visibles.count())
        pagina.fill('#q', '')
        pagina.wait_for_timeout(150)

        # «Sugerencias de hoy» y «Importar Excel» (sin importador: avisa)
        pagina.click('.modos [data-modo="0"]')
        pagina.wait_for_timeout(400)
        sugeridas = pagina.locator('#tarjetas .tarjeta').count()
        check('04 Sugerencias de hoy propone claves del catálogo disponible',
              sugeridas > 0 and sugeridas <= 10, 'sugeridas=%d' % sugeridas)
        pagina.click('.modos [data-modo="2"]')
        pagina.wait_for_timeout(300)
        aviso = pagina.locator('#msg').inner_text().lower()
        check('05 Importar Excel avisa que no hay importador y conserva la vía actual',
              'no hay importador' in aviso and 'publicar' in aviso, aviso[:90])
        # limpiar la bandeja para seguir con la selección explícita
        pagina.click('#ajustes summary')
        pagina.click('#verBib')
        check('Configuración abre Biblioteca sin cambiar la selección',
              pagina.locator('#panel_biblioteca').is_visible()
              and not pagina.locator('#verBandeja').count()
              and pagina.locator('#tarjetas .tarjeta').count() == sugeridas)
        pagina.click('#cerrar')
        for _ in range(sugeridas):
            pagina.locator('#tbody .sel:checked').first.uncheck()
        check('06 La bandeja vuelve a quedar vacía tras quitar las sugerencias',
              pagina.locator('#tarjetas .tarjeta').count() == 0)

        # selección y precio por clave
        for clave, precio in (('AC 010', '25.00'), ('AZ 111', '18.00'),
                              ('AZ 002', '30.00'), ('AZ 003', '30.00')):
            fila = pagina.locator('#tbody tr[data-key="%s"]' % clave)
            fila.locator('.sel').check()
            pagina.wait_for_timeout(150)
            fila.locator('.precio').fill(precio)
            pagina.wait_for_timeout(150)
        tarjetas = pagina.locator('#tarjetas .tarjeta')
        check('07 La selección agrega publicaciones a la bandeja',
              tarjetas.count() == 4, 'tarjetas=%d' % tarjetas.count())
        check('08 El precio se edita en la fila de cada clave',
              pagina.locator('#tbody tr[data-key="AZ 002"] .precio').input_value() == '30.00')

        # nombre comercial y presentación de las dos variantes de un mismo producto
        for clave in ('AZ 002', 'AZ 003'):
            pagina.locator('#tbody tr[data-key="%s"] .editar' % clave).click()
            pagina.wait_for_timeout(250)
            pagina.fill('#nombre', 'Marcatexto Vision Plus')
            pagina.wait_for_timeout(200)
            pagina.fill('#unidad', 'Por pieza')
            pagina.wait_for_timeout(200)
            pagina.fill('#precio', '30.00')
            pagina.click('#cerrar')
            pagina.wait_for_timeout(200)
        for clave, unidad, precio in (('AC 010', 'Por pliego', '25.00'),
                                      ('AZ 111', 'Por pieza', '18.00')):
            pagina.locator('#tbody tr[data-key="%s"] .editar' % clave).click()
            pagina.wait_for_timeout(250)
            pagina.fill('#unidad', unidad)
            pagina.wait_for_timeout(200)
            pagina.fill('#precio', precio)
            pagina.click('#cerrar')
            pagina.wait_for_timeout(200)
        pagina.screenshot(path=str(SALIDA / 'paso1_productos.png'), full_page=True)

        # ---------------------------------------------------------- paso 2
        pagina.click('#ir_fotos')
        pagina.wait_for_timeout(400)
        check('09 El flujo salta a Fotografías',
              pagina.locator('#paso2').is_visible() and not pagina.locator('#paso1').is_visible())
        check('10 Se ven las cuatro tarjetas',
              pagina.locator('#foto_resumen').is_visible()
              and pagina.locator('#mosaico article').count() == 4,
              'lista=%d' % pagina.locator('#mosaico article').count())
        for indice, foto in enumerate(fotos):
            pagina.locator('#mosaico article').nth(indice).click()
            pagina.wait_for_timeout(200)
            with pagina.expect_file_chooser() as fc:
                pagina.locator('#mosaico article').nth(indice).get_by_text('Subir foto').click()
            fc.value.set_files(str(foto))
            pagina.wait_for_timeout(700)
            pagina.locator('#mosaico article').nth(indice).get_by_text('Correcta').click()
            pagina.wait_for_function("document.querySelectorAll('#mosaico article.listo').length === %s" % (indice+1))
        pendientes = pagina.locator('#foto_resumen').inner_text()
        check('11 Las cuatro publicaciones tienen fotografía',
              pagina.locator('#mosaico article.listo').count() == 4,
              'panel=%s' % pendientes[:80])
        pagina.screenshot(path=str(SALIDA / 'paso2_fotografias.png'), full_page=True)

        # la bandeja sobrevive a los cambios de pantalla
        pagina.click('#volver_productos')
        pagina.wait_for_timeout(300)
        pagina.click('#ir_fotos')
        pagina.wait_for_timeout(400)
        check('12 Con todas las fotos listas se salta la pantalla de fotografías',
              pagina.locator('#paso3').is_visible())
        check('13 La bandeja se conserva al cambiar de paso, sin recargar',
              pagina.locator('#tarjetas .tarjeta').count() == 4)

        # ---------------------------------------------------------- paso 3
        check('14 El flujo llega a Revisar y enviar',
              pagina.locator('#paso3').is_visible())
        check('15 La galería muestra una tarjeta por publicación',
              pagina.locator('#rev_galeria .pub').count() == 4)

        for indice, tipo in enumerate(('A', 'B')):
            pagina.locator('#rev_galeria .pub').nth(indice).click()
            pagina.locator('#ventana3 .plantilla').select_option(tipo)
            pagina.click('#cerrar3')
        for indice in (2, 3):
            pagina.locator('#rev_galeria .pub').nth(indice).click()
            pagina.click('#ventana3 summary')
            pagina.locator('.marcar').check()
            pagina.click('#cerrar3' if indice == 2 else '#agrupar')
        check('16 Las claves del mismo producto se agrupan en un estado',
              pagina.locator('#rev_galeria .pub').count() == 3)
        pagina.locator('#rev_galeria .pub').nth(2).click()
        pagina.click('#ventana3 summary')
        check('17 El grupo usa la plantilla C y lista sus dos claves',
              pagina.locator('#ventana3 select').input_value() == 'C'
              and all(k in pagina.inner_text('#ventana3') for k in ['AZ 002', 'AZ 003']))
        pagina.click('#cerrar3')
        pagina.click('#exportar')
        pagina.check('#confirmar_todas')
        check('18 Confirmar todas deja las publicaciones listas',
              pagina.evaluate("ventana.estado.items.every(i=>ventana.estadoDe(i)==='LISTA')"))
        check('19 La descarga se habilita tras confirmar',
              pagina.get_by_text('Descargar archivo ZIP').is_enabled())
        pagina.click('#cerrar3')
        muestras = []
        for indice, etiqueta in enumerate(('A', 'B', 'C')):
            pagina.locator('#rev_galeria .pub').nth(indice).click()
            pagina.click('#ventana3 summary')
            with pagina.expect_download(timeout=15000) as descarga:
                pagina.click('#png3')
            pagina.click('#cerrar3')
            ruta = SALIDA / ('muestra_%s.png' % etiqueta)
            descarga.value.save_as(str(ruta))
            muestras.append(ruta)
        medidas = [Image.open(r).size for r in muestras]
        check('20 Los tres PNG de muestra salen en 1080 x 1920',
              all(m == (1080, 1920) for m in medidas), str(medidas))
        nombres = [Image.open(r).getpixel((12, 12)) for r in muestras]
        check('21 Cada muestra usa su propia plantilla',
              nombres[0] != nombres[1] and nombres[1] != nombres[2], str(nombres))
        pagina.screenshot(path=str(SALIDA / 'paso3_revision.png'), full_page=True)

        # vista de una por una
        pagina.locator('#rev_galeria .pub').first.click()
        pagina.keyboard.press('ArrowRight')
        check('22 Ampliar y pasar a la segunda publicación',
              pagina.locator('#ventana3 canvas').count() == 1 and '2 de 3' in pagina.inner_text('#cab3'))
        pagina.click('#cerrar3')

        check('23 Sin errores de consola en el recorrido',
              not errores, str(errores[:3]))
        navegador.close()
    print('')
    print('FALLOS: %d' % len(FALLOS))
    for f in FALLOS:
        print(' -', f)
    return 1 if FALLOS else 0


if __name__ == '__main__':
    sys.exit(main())
