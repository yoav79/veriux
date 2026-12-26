"""QA de Reyes Studio · U02 (bandeja) + U02B (buscador de fotografías).

Ejecuta:
  A) los 16 QA obligatorios de U02 en modo archivo (file://, sin servidor),
  B) los mismos 16 QA servidos por el servicio local (http://127.0.0.1),
  C) los 12 QA de U02B.

Uso:  python QA.py
Requiere playwright + chromium (Linux/Windows). Los datos son ficticios.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
import struct, zlib, tempfile, sys, os, subprocess, time, socket, base64, json

root = Path(__file__).resolve().parent
uri = (root / 'ABRIR.html').as_uri()
tmp = Path(tempfile.mkdtemp(prefix='veriux_qa_'))
fallos = []
SECCION = ''


def check(nombre, cond, detalle=''):
    print(('PASS' if cond else 'FAIL'), SECCION + nombre, detalle)
    if not cond:
        fallos.append(SECCION + nombre)


def png_solido(ruta, color):
    """PNG de 8x8 en un solo color (imagen de prueba ficticia)."""
    w = h = 8
    raw = b''.join(b'\x00' + bytes(color) * w for _ in range(h))

    def chunk(tipo, datos):
        return (struct.pack('>I', len(datos)) + tipo + datos +
                struct.pack('>I', zlib.crc32(tipo + datos) & 0xffffffff))

    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    ruta.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
                     chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def dim_png(ruta):
    return struct.unpack('>II', Path(ruta).read_bytes()[16:24])


def tarjetas(page):
    return page.locator('#tarjetas .tarjeta')


ESPERAR_GRUPO = """(c) => {
  const g = [...document.querySelectorAll('.grupo')].find(x => x.dataset.consulta === c)
  if (!g) return false
  const e = g.querySelector('.estado-bs').textContent
  return !/Buscando/.test(e)
}"""


def esperar_grupo(page, consulta, timeout=90000):
    """Espera a que el grupo de esa consulta termine (no esté buscando)."""
    page.wait_for_function(ESPERAR_GRUPO, arg=consulta, timeout=timeout)


def estado_de(page, i):
    return tarjetas(page).nth(i).locator('.estado').inner_text().strip()


def claves(page):
    return [tarjetas(page).nth(i).locator('.clave').inner_text().split(' · ')[0]
            for i in range(tarjetas(page).count())]


def completa(page, idx, nombre=None, precio='12.34', unidad='Prueba por pieza',
             foto=None, confirmar=True):
    """Prepara una publicación en el editor y la deja confirmada."""
    page.select_option('#sku', str(idx))
    if nombre is not None:
        page.fill('#nombre', nombre)
    page.fill('#precio', precio)
    page.fill('#unidad', unidad)
    page.set_input_files('#foto', foto or (root / 'logo.webp'))
    page.wait_for_function(
        "document.getElementById('foto_estado').textContent.includes('Foto guardada')")
    if confirmar:
        page.check('#ok')


def agregar(page, idx, **kw):
    antes = tarjetas(page).count()
    completa(page, idx, **kw)
    page.click('#agregar')
    page.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1", arg=antes)
    return tarjetas(page).count()


def borrar_primera(page):
    n = tarjetas(page).count()
    page.click('#tarjetas .tarjeta:nth-child(1) button[data-accion=borrar]')
    page.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n - 1", arg=n)


PIX = "() => {const d = document.getElementById('cv').getContext('2d')" \
      ".getImageData(540, 960, 1, 1).data; return [d[0], d[1], d[2]]}"
PIX_MINI = "(i) => {const c = document.querySelectorAll('#tarjetas .tarjeta')[i]" \
           ".querySelector('canvas.miniatura'); const d = c.getContext('2d')" \
           ".getImageData(120, 213, 1, 1).data; return [d[0], d[1], d[2]]}"


def regresion(page, navegador, base, con_sin_red=True):
    """Los 16 QA obligatorios de U02 (más la regresión de U01)."""
    dialogos = []
    page.on('dialog', lambda d: (dialogos.append((d.type, d.message)), d.accept()))
    page.goto(base)

    # ---------------------------------------------------------------- 1
    # Regresión U01: los 18 productos siguen limpiando precio y aprobación
    # al cambiar de clave y exportan un PNG de 1080 x 1920.
    regresion_ok = True
    for i in range(page.locator('#sku option').count()):
        page.select_option('#sku', str(i))
        if page.input_value('#precio') or page.is_checked('#ok'):
            regresion_ok = False
            break
        completa(page, i)
        with page.expect_download(timeout=5000) as d:
            page.click('#descargar')
        if dim_png(d.value.path()) != (1080, 1920):
            regresion_ok = False
            break
    check('01 Regresión U01 (18 productos, PNG 1080x1920)', regresion_ok)

    # ---------------------------------------------------------------- 2
    total = agregar(page, 0)
    for i in range(1, 10):
        total = agregar(page, i)
    check('02 Agregar 10 productos distintos',
          total == 10 and page.inner_text('#i_prep') == '10'
          and page.inner_text('#i_espacios') == '0',
          'preparadas=%s espacios=%s' % (page.inner_text('#i_prep'),
                                         page.inner_text('#i_espacios')))

    # ---------------------------------------------------------------- 3
    page.select_option('#sku', '2')          # clave ya en la bandeja
    dup_bloqueado = page.is_disabled('#agregar') \
        and 'ya está en la bandeja' in page.inner_text('#nota_editor')
    n_tras_duplicado = tarjetas(page).count()
    check('03 Impedir claves duplicadas',
          dup_bloqueado and n_tras_duplicado == 10,
          page.inner_text('#nota_editor'))

    # ---------------------------------------------------------------- 4
    page.select_option('#sku', '12')         # clave libre, bandeja llena
    lleno_bloqueado = page.is_disabled('#agregar') \
        and 'llena' in page.inner_text('#nota_editor')
    n_tras_once = tarjetas(page).count()
    check('04 Impedir agregar el producto número 11',
          lleno_bloqueado and n_tras_once == 10,
          page.inner_text('#nota_editor'))

    # ---------------------------------------------------------------- 5
    # Editar una publicación (la tercera) sin afectar las demás.
    clave_3 = claves(page)[2]
    nombre_1 = tarjetas(page).nth(0).locator('.nombre').inner_text()
    nombre_2 = tarjetas(page).nth(1).locator('.nombre').inner_text()
    nombre_4 = tarjetas(page).nth(3).locator('.nombre').inner_text()
    page.click('#tarjetas .tarjeta:nth-child(3) button[data-accion=ver]')
    page.wait_for_function(
        "k => document.getElementById('pv').textContent.includes(k)", arg=clave_3)
    page.fill('#nombre', 'NOMBRE COMERCIAL EDITADO')
    page.wait_for_function(
        "document.querySelectorAll('#tarjetas .tarjeta')[2]"
        ".querySelector('.nombre').textContent.includes('EDITADO')")
    otras_ok = (tarjetas(page).nth(0).locator('.nombre').inner_text() == nombre_1
                and tarjetas(page).nth(1).locator('.nombre').inner_text() == nombre_2
                and tarjetas(page).nth(3).locator('.nombre').inner_text() == nombre_4)
    check('05 Editar una publicación sin afectar las demás', otras_ok)

    # ---------------------------------------------------------------- 6
    n_antes = tarjetas(page).count()
    borrar_primera(page)
    check('06 Eliminar una publicación con confirmación',
          tarjetas(page).count() == n_antes - 1
          and any(d[0] == 'confirm' for d in dialogos),
          'diálogos: %s' % [d[0] for d in dialogos[-2:]])

    # ---------------------------------------------------------------- 7
    orden_antes = claves(page)
    page.click('#tarjetas .tarjeta:nth-child(1) button[data-accion=bajar]')
    orden_despues = claves(page)
    page.click('#tarjetas .tarjeta:nth-child(2) button[data-accion=subir]')
    orden_final = claves(page)
    reordeno = (orden_despues == [orden_antes[1], orden_antes[0]] + orden_antes[2:]
                and orden_final == orden_antes)
    check('07 Subir y bajar de posición', reordeno,
          '%s -> %s' % ('/'.join(orden_antes[:3]), '/'.join(orden_final[:3])))

    # ---------------------------------------------------------------- 8
    # Publicación incompleta: sin precio, sin unidad y sin foto.
    page.select_option('#sku', '15')
    page.fill('#nombre', 'BOL PIN POINT FINO NEGRO')
    page.click('#agregar')
    page.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1",
        arg=tarjetas(page).count() - 1)
    ultima = tarjetas(page).count() - 1
    falta = tarjetas(page).nth(ultima).locator('.faltantes').inner_text()
    check('08 Validar publicaciones incompletas',
          estado_de(page, ultima) == 'INCOMPLETA'
          and 'precio' in falta and 'unidad' in falta and 'fotografía' in falta
          and tarjetas(page).nth(ultima).locator(
              'button[data-accion=descargar]').is_disabled(),
          falta)

    # ---------------------------------------------------------------- 9
    # Al cambiar un dato comercial se reinicia la confirmación.
    page.click('#tarjetas .tarjeta:nth-child(1) button[data-accion=ver]')
    page.wait_for_function("document.getElementById('pv').textContent.length > 0")
    page.check('#ok')
    page.wait_for_function(
        "document.querySelector('#tarjetas .tarjeta .estado').textContent === 'LISTA'")
    page.fill('#precio', '99.99')
    check('09 La confirmación se invalida al cambiar un dato',
          not page.is_checked('#ok') and estado_de(page, 0) != 'LISTA',
          'estado=%s' % estado_de(page, 0))

    # --------------------------------------------------------------- 10
    page.fill('#precio', '12.34')
    page.check('#ok')
    page.wait_for_function(
        "document.querySelector('#tarjetas .tarjeta .estado').textContent === 'LISTA'")
    with page.expect_download(timeout=5000) as d:
        page.click('#tarjetas .tarjeta:nth-child(1) button[data-accion=descargar]')
    descarga_ok = (dim_png(d.value.path()) == (1080, 1920)
                   and d.value.suggested_filename.endswith('.png'))
    check('10 Descargar individualmente una publicación lista', descarga_ok)

    # --------------------------------------------------------------- 11
    medidas = page.evaluate(
        "() => {const c = document.getElementById('cv'); return [c.width, c.height]}")
    check('11 Vista previa en 1080 x 1920', medidas == [1080, 1920], str(medidas))

    # --------------------------------------------------------------- 12
    # Las fotografías no se mezclan entre publicaciones.
    for _ in range(3):
        borrar_primera(page)
    rojo = tmp / 'rojo.png'
    azul = tmp / 'azul.png'
    png_solido(rojo, (255, 0, 0))
    png_solido(azul, (0, 0, 255))
    agregar(page, 11, precio='10.00', foto=rojo)
    idx_rojo = tarjetas(page).count() - 1
    agregar(page, 12, precio='20.00', foto=azul)
    idx_azul = tarjetas(page).count() - 1
    mini_rojo = page.evaluate(PIX_MINI, idx_rojo)
    mini_azul = page.evaluate(PIX_MINI, idx_azul)
    page.click('#tarjetas .tarjeta:nth-child(%d) button[data-accion=ver]' % (idx_rojo + 1))
    page.wait_for_function("document.getElementById('pv').textContent.length > 0")
    pix_rojo = page.evaluate(PIX)
    page.click('#tarjetas .tarjeta:nth-child(%d) button[data-accion=ver]' % (idx_azul + 1))
    page.wait_for_function("document.getElementById('pv').textContent.length > 0")
    pix_azul = page.evaluate(PIX)
    fotos_ok = (mini_rojo[0] > 200 and mini_rojo[1] < 60 and mini_rojo[2] < 60
                and mini_azul[2] > 200 and mini_azul[0] < 60 and mini_azul[1] < 60
                and pix_rojo[0] > 200 and pix_rojo[2] < 60
                and pix_azul[2] > 200 and pix_azul[0] < 60)
    check('12 Las fotografías no se mezclan entre publicaciones', fotos_ok,
          'mini rojo=%s mini azul=%s vista rojo=%s vista azul=%s'
          % (mini_rojo, mini_azul, pix_rojo, pix_azul))

    # --------------------------------------------------------------- 13
    # Funcionamiento sin conexión: sin peticiones a internet y con la red
    # cortada la aplicación sigue preparando y descargando.
    if con_sin_red:
        ctx = navegador.new_context()
        ctx.set_offline(True)
        pag_sin_red = ctx.new_page()
        peticiones = []
        pag_sin_red.on('request', lambda r: peticiones.append(r.url))
        pag_sin_red.goto(base)
        completa(pag_sin_red, 0)
        with pag_sin_red.expect_download(timeout=5000) as d:
            pag_sin_red.click('#descargar')
        sin_red_ok = (dim_png(d.value.path()) == (1080, 1920)
                      and not any(u.startswith('http') for u in peticiones))
        check('13 Funcionamiento sin conexión', sin_red_ok,
              'peticiones externas: %s' % [u for u in peticiones if u.startswith('http')])
        pag_sin_red.close()
        ctx.close()

    # --------------------------------------------------------------- 14
    # Un borrador puede completarse después.
    page.select_option('#sku', '16')
    page.fill('#nombre', 'REPUESTO CUTTER CHICO EDITADO')
    page.click('#borrador')
    page.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1",
        arg=tarjetas(page).count() - 1)
    ult = tarjetas(page).count() - 1
    fue_borrador = estado_de(page, ult) == 'BORRADOR'
    page.click('#tarjetas .tarjeta:nth-child(%d) button[data-accion=ver]' % (ult + 1))
    page.fill('#precio', '15.00')
    page.fill('#unidad', 'Prueba por pieza')
    page.set_input_files('#foto', root / 'logo.webp')
    page.wait_for_function(
        "document.getElementById('foto_estado').textContent.includes('Foto guardada')")
    page.check('#ok')
    page.wait_for_function(
        "document.querySelectorAll('#tarjetas .tarjeta')[%d]"
        ".querySelector('.estado').textContent === 'LISTA'" % ult)
    with page.expect_download(timeout=5000) as d:
        page.click('#tarjetas .tarjeta:nth-child(%d) button[data-accion=descargar]'
                   % (ult + 1))
    check('14 Un borrador puede completarse después',
          fue_borrador and dim_png(d.value.path()) == (1080, 1920))

    # --------------------------------------------------------------- 15
    # Aviso al abandonar la página con publicaciones sin guardar.
    pag_vacia = navegador.new_page()
    pag_vacia.goto(base)
    aviso_vacio = pag_vacia.evaluate(
        "() => {const e = new Event('beforeunload', {cancelable: true});"
        " window.dispatchEvent(e); return e.defaultPrevented}")
    pag_con = navegador.new_page()
    pag_con.goto(base)
    agregar(pag_con, 0)
    aviso_con = pag_con.evaluate(
        "() => {const e = new Event('beforeunload', {cancelable: true});"
        " window.dispatchEvent(e); return e.defaultPrevented}")
    check('15 Aviso antes de abandonar la página con publicaciones sin guardar',
          aviso_vacio is False and aviso_con is True,
          'vacio=%s con=%s' % (aviso_vacio, aviso_con))
    pag_vacia.close()
    pag_con.close()

    # --------------------------------------------------------------- 16
    # Revisión de interfaz: sin desbordamiento horizontal, indicadores
    # coherentes, miniaturas dibujadas y sin errores en la consola.
    pag_ui = navegador.new_page(viewport={'width': 1280, 'height': 900})
    errores = []
    pag_ui.on('console', lambda m: errores.append(m.text) if m.type == 'error' else None)
    pag_ui.on('pageerror', lambda e: errores.append(str(e)))
    pag_ui.goto(base)
    agregar(pag_ui, 0)
    agregar(pag_ui, 1, precio='8.50')
    pag_ui.select_option('#sku', '2')
    pag_ui.click('#borrador')
    pag_ui.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1", arg=2)
    desborde = pag_ui.evaluate(
        "() => document.documentElement.scrollWidth - window.innerWidth")
    cuentas = pag_ui.evaluate(
        "() => [i_prep.textContent, i_listas.textContent, i_pend.textContent,"
        " i_espacios.textContent]")
    miniaturas = pag_ui.evaluate(
        "() => [...document.querySelectorAll('#tarjetas .tarjeta canvas.miniatura')]"
        ".map(c => {const d = c.getContext('2d').getImageData(120, 213, 1, 1).data;"
        " return d[0] + d[1] + d[2]})")
    pixeles = pag_ui.evaluate(PIX)
    ui_ok = (desborde <= 0 and cuentas == ['3', '2', '1', '7']
             and all(v > 0 for v in miniaturas) and sum(pixeles) > 0
             and not errores)
    check('16 Revisión de interfaz', ui_ok,
          'desborde=%s cuentas=%s miniaturas=%s pixeles=%s errores=%s'
          % (desborde, cuentas, miniaturas, pixeles, errores[:2]))
    pag_ui.close()


# --------------------------------------------------------------- U02B
def puerto_libre():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def arrancar_servidor(puerto, proxy_muerto=None):
    entorno = dict(os.environ)
    if proxy_muerto:
        entorno['HTTPS_PROXY'] = 'http://127.0.0.1:%d' % proxy_muerto
        entorno['HTTP_PROXY'] = 'http://127.0.0.1:%d' % proxy_muerto
    proceso = subprocess.Popen(
        [str(root / '.venv/bin/python'), '-m', 'uvicorn', 'servidor.app:app',
         '--host', '127.0.0.1', '--port', str(puerto)],
        cwd=str(root), env=entorno,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            import urllib.request
            urllib.request.urlopen('http://127.0.0.1:%d/api/estado' % puerto, timeout=1)
            return proceso
        except Exception:
            time.sleep(0.5)
    return proceso


def u02b(navegador, base):
    pagina = navegador.new_page(viewport={'width': 1280, 'height': 950})
    errores = []
    pagina.on('console', lambda m: errores.append(m.text) if m.type == 'error' else None)
    pagina.on('pageerror', lambda e: errores.append(str(e)))
    pagina.goto(base)
    pagina.wait_for_function("() => document.querySelectorAll('#sku option').length > 0")

    # ------------------------------------------------------------ C02
    # Búsqueda individual: resultados reales con fuente, resolución y licencia.
    pagina.select_option('#sku', '0')
    pagina.click('#buscar_una')
    pagina.wait_for_selector('#panel_buscador:not([hidden])')
    pagina.wait_for_selector('.grupo')
    grupo = pagina.locator('.grupo').first
    grupo.locator('.bs-consulta').fill('boligrafo negro')
    grupo.locator('.bs-buscar').click()
    esperar_grupo(pagina, 'boligrafo negro')
    pagina.wait_for_timeout(500)
    n_resultados = pagina.locator('.grupo .resultado').count()
    estado_busqueda = grupo.locator('.estado-bs').inner_text()
    detalle = pagina.locator('.grupo .rs-detalle').first.inner_text() if n_resultados else ''
    con_detalle = (n_resultados > 0
                   and 'Wikimedia Commons' in detalle
                   and 'px' in detalle
                   and 'Licencia' in detalle
                   and pagina.locator('.grupo .rs-link').count() > 0)
    check('01 Búsqueda individual con resultados reales', con_detalle,
          'resultados=%d estado=%s' % (n_resultados, estado_busqueda))

    # ------------------------------------------------------------ C03
    # Selección de fotografía: se aplica a la publicación y reinicia la
    # aprobación comercial.
    try:
        pagina.fill('#precio', '25.00')
        pagina.fill('#unidad', 'Por pieza')
        pagina.wait_for_timeout(200)
        grupo.locator('.rs-seleccionar').first.click()
        pagina.wait_for_function(
            "() => document.querySelector('.grupo .estado-bs').textContent"
            ".includes('Fotografía seleccionada')", timeout=60000)
        foto_seleccionada = pagina.evaluate(
            "() => {const d = window.ventana.actual(); return !!(d && d.photo)}")
        check('02 Seleccionar una fotografía la aplica a la publicación', foto_seleccionada,
              pagina.locator('.grupo .estado-bs').inner_text())

    except Exception as exc:
        check('02 Seleccionar una fotografía la aplica a la publicación', False, 'error: %s' % str(exc)[:160])

    # ------------------------------------------------------------ C04
    # Reemplazo: una segunda búsqueda con otra consulta cambia la foto.
    try:
        grupo.locator('.bs-consulta').fill('tijeras')
        grupo.locator('.bs-buscar').click()
        esperar_grupo(pagina, 'tijeras')
        pagina.wait_for_timeout(400)
        nombre_antes = pagina.evaluate(
            "() => {const d = window.ventana.actual(); return d && d.photo ? d.photo.name : ''}")
        if pagina.locator('.grupo .rs-seleccionar').count():
            pagina.locator('.grupo .rs-seleccionar').first.click()
            pagina.wait_for_function(
                "() => document.querySelector('.grupo .estado-bs').textContent"
                ".includes('Fotografía seleccionada')", timeout=60000)
        nombre_despues = pagina.evaluate(
            "() => {const d = window.ventana.actual(); return d && d.photo ? d.photo.name : ''}")
        check('03 Reemplazar la fotografía con otra búsqueda', bool(nombre_despues)
              and nombre_antes != nombre_despues,
              'antes=%s despues=%s' % (nombre_antes, nombre_despues))

    except Exception as exc:
        check('03 Reemplazar la fotografía con otra búsqueda', False, 'error: %s' % str(exc)[:160])

    # ------------------------------------------------------------ C05
    # La aprobación comercial se reinicia al cambiar la fotografía.
    try:
        pagina.check('#ok')
        pagina.wait_for_timeout(200)
        grupo.locator('.bs-consulta').fill('goma')
        grupo.locator('.bs-buscar').click()
        esperar_grupo(pagina, 'goma')
        pagina.wait_for_timeout(400)
        if pagina.locator('.grupo .rs-seleccionar').count():
            pagina.locator('.grupo .rs-seleccionar').first.click()
            pagina.wait_for_function(
                "() => document.querySelector('.grupo .estado-bs').textContent"
                ".includes('Fotografía seleccionada')", timeout=60000)
        reinicio = not pagina.is_checked('#ok')
        check('04 La aprobación comercial se reinicia al cambiar la foto', reinicio,
              'confirmada=%s' % pagina.is_checked('#ok'))

    except Exception as exc:
        check('04 La aprobación comercial se reinicia al cambiar la foto', False, 'error: %s' % str(exc)[:160])

    # ------------------------------------------------------------ C06
    # Lote de 10: un grupo por publicación y avance visible.
    pagina2 = navegador.new_page(viewport={'width': 1280, 'height': 950})
    pagina2.goto(base)
    pagina2.wait_for_function("() => document.querySelectorAll('#sku option').length > 0")
    for i in range(10):
        pagina2.select_option('#sku', str(i))
        pagina2.click('#agregar')
        pagina2.wait_for_function(
            "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1", arg=i)
    pagina2.click('#bs_todas')
    pagina2.wait_for_function("() => document.querySelectorAll('.grupo').length === 10",
                               timeout=120000)
    pagina2.wait_for_function(
        "() => /terminada|cancelada/.test(document.getElementById('bs_texto').textContent)",
        timeout=180000)
    grupos = pagina2.locator('.grupo').count()
    estados = [pagina2.locator('.grupo').nth(i).locator('.estado-bs').inner_text()
               for i in range(grupos)]
    progreso = pagina2.inner_text('#bs_texto')
    check('05 Búsqueda por lote de 10 publicaciones',
          grupos == 10 and all(e.strip() for e in estados) and '10 de 10' in progreso,
          'grupos=%d progreso=%r' % (grupos, progreso))

    # ------------------------------------------------------------ C07
    # Cancelación de una búsqueda en curso.
    pagina3 = navegador.new_page(viewport={'width': 1280, 'height': 950})
    pagina3.goto(base)
    pagina3.wait_for_function("() => document.querySelectorAll('#sku option').length > 0")
    for i in range(3):
        pagina3.select_option('#sku', str(i))
        pagina3.click('#agregar')
        pagina3.wait_for_function(
            "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1", arg=i)
    for i in range(3):
        pagina3.locator('#tarjetas .tarjeta').nth(i).locator(
            'button[data-accion=buscar]').click()
    pagina3.wait_for_function("() => document.querySelectorAll('.grupo').length === 3",
                               timeout=90000)
    # consultas propias: no están en la caché, la búsqueda tarda lo bastante
    for i in range(3):
        pagina3.locator('.grupo').nth(i).locator('.bs-consulta').fill(
            'cancelar prueba %d' % i)
    pagina3.click('#bs_todas')
    pagina3.wait_for_function(
        "() => [...document.querySelectorAll('.grupo .estado-bs')]"
        ".some(e => e.textContent.includes('Buscando'))", timeout=60000)
    pagina3.evaluate("() => document.getElementById('bs_cancelar').click()")
    pagina3.wait_for_function(
        "() => /cancelada/i.test(document.getElementById('bs_texto').textContent)",
        timeout=60000)
    cancelado = 'cancelada' in pagina3.inner_text('#bs_texto').lower()
    estados = [pagina3.locator('.grupo').nth(i).locator('.estado-bs').inner_text()
               for i in range(3)]
    check('06 Cancelar la búsqueda en curso', cancelado,
          '%s estados=%s' % (pagina3.inner_text('#bs_texto'), estados))
    pagina3.close()
    pagina2.close()

    # ------------------------------------------------------------ C08
    # Consulta sin resultados: mensaje claro y alternativas disponibles.
    pagina4 = navegador.new_page(viewport={'width': 1280, 'height': 950})
    pagina4.goto(base)
    pagina4.wait_for_function("() => document.querySelectorAll('#sku option').length > 0")
    pagina4.select_option('#sku', '0')
    pagina4.click('#buscar_una')
    pagina4.wait_for_selector('.grupo')
    g4 = pagina4.locator('.grupo').first
    g4.locator('.bs-consulta').fill('zzzqqqxyz123456')
    g4.locator('.bs-buscar').click()
    esperar_grupo(pagina4, 'zzzqqqxyz123456')
    estado4 = g4.locator('.estado-bs').inner_text()
    alternativas = pagina4.locator('.grupo .bs-alternativas button').count()
    check('07 Mensaje claro y alternativas cuando no hay resultados',
          'Sin resultados' in estado4 and alternativas >= 4,
          'estado=%s alternativas=%d' % (estado4, alternativas))

    # ------------------------------------------------------------ C09
    # Los enlaces externos se abren con la consulta preparada (sin raspar).
    pagina4.evaluate("() => {window.__abierto = null;"
                     " window.open = u => { window.__abierto = u; return null }}")
    g4.locator('.bs-google').click()
    pagina4.wait_for_function("() => !!window.__abierto", timeout=10000)
    url_externo = pagina4.evaluate("() => window.__abierto")
    check('08 Los proveedores externos entregan un enlace con la consulta',
          'google.com' in url_externo and 'zzzqqqxyz123456' in url_externo,
          url_externo[:110])

    # ------------------------------------------------------------ C10
    # Carga por portapapeles.
    pagina5 = navegador.new_page(viewport={'width': 1280, 'height': 950})
    pagina5.goto(base)
    pagina5.wait_for_function("() => document.querySelectorAll('#sku option').length > 0")
    pagina5.select_option('#sku', '0')
    pagina5.click('#buscar_una')
    pagina5.wait_for_selector('.grupo')
    g5 = pagina5.locator('.grupo').first
    g5.locator('.bs-consulta').fill('cuaderno')
    g5.locator('.bs-buscar').click()
    esperar_grupo(pagina5, 'cuaderno')
    pegada = pagina5.evaluate(
        """(b64) => {
          const bin = atob(b64)
          const bytes = new Uint8Array(bin.length)
          for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
          const archivo = new File([bytes], 'pegada.png', {type: 'image/png'})
          const dt = new DataTransfer()
          dt.items.add(archivo)
          const g = document.querySelector('.grupo')
          g.dispatchEvent(new ClipboardEvent('paste',
            {clipboardData: dt, bubbles: true, cancelable: true}))
          return true
        }""", base64.b64encode((root / 'logo.webp').read_bytes()).decode())
    pagina5.wait_for_function(
        "() => document.querySelector('.grupo .estado-bs').textContent"
        ".includes('Fotografía seleccionada')", timeout=30000)
    check('09 Cargar una fotografía desde el portapapeles', pegada,
          pagina5.locator('.grupo .estado-bs').inner_text())
    pagina5.close()
    pagina4.close()

    # ------------------------------------------------------------ C11
    # Verificación de la exportación PNG con la foto elegida por búsqueda.
    pagina.click('#agregar')
    pagina.wait_for_function(
        "n => document.querySelectorAll('#tarjetas .tarjeta').length === n + 1", arg=0)
    pagina.check('#ok')
    pagina.wait_for_timeout(300)
    con_foto = pagina.evaluate("() => !!window.ventana.actual().photo")
    with pagina.expect_download(timeout=10000) as d:
        pagina.click('#descargar')
    ruta = d.value.path()
    png_ok = dim_png(ruta) == (1080, 1920) and ruta.stat().st_size > 8000
    check('10 Exportar PNG 1080x1920 con la fotografía buscada', png_ok and con_foto,
          'bytes=%d' % ruta.stat().st_size)

    check('11 Sin errores de JavaScript en la consola', not errores, str(errores[:2]))
    pagina.close()


def guiones(base):
    """Verificación de los guiones de instalación y arranque."""
    faltan = [n for n in ('instalar.sh', 'iniciar.sh', 'instalar.bat', 'iniciar.bat',
                           'requirements.txt') if not (root / n).exists()]
    bash_ok = True
    for n in ('instalar.sh', 'iniciar.sh'):
        if (root / n).exists():
            p = subprocess.run(['bash', '-n', str(root / n)], capture_output=True)
            bash_ok = bash_ok and p.returncode == 0
    venv = root / '.venv/bin/python'
    deps_ok = False
    if venv.exists():
        p = subprocess.run([str(venv), '-c',
                            'import fastapi, uvicorn, httpx, PIL; print("ok")'],
                           capture_output=True, text=True)
        deps_ok = p.returncode == 0 and 'ok' in p.stdout
    contenido_ok = all(texto in (root / n).read_text(encoding='utf-8', errors='ignore')
                       for n, texto in (('instalar.sh', 'requirements.txt'),
                                        ('iniciar.sh', 'uvicorn'),
                                        ('instalar.bat', 'requirements.txt'),
                                        ('iniciar.bat', 'uvicorn')))
    navegador_ok = any(x in (root / 'iniciar.sh').read_text(encoding='utf-8')
                        for x in ('xdg-open', 'webbrowser'))
    return not faltan and bash_ok and deps_ok and contenido_ok and navegador_ok, \
        'faltan=%s bash=%s deps=%s contenido=%s navegador=%s' % (
            faltan, bash_ok, deps_ok, contenido_ok, navegador_ok)


if __name__ == '__main__':
    with sync_playwright() as pw:
        navegador = pw.chromium.launch()

        SECCION = '[A/archivo] '
        globals()['SECCION'] = SECCION
        print('--- Sección A: regresión U01/U02 en modo archivo (sin servidor) ---')
        pagina = navegador.new_page()
        regresion(pagina, navegador, uri, con_sin_red=True)
        pagina.close()

        print('--- Sección B: regresión U01/U02 servida por el servicio local ---')
        puerto = puerto_libre()
        servidor = arrancar_servidor(puerto)
        base = 'http://127.0.0.1:%d/' % puerto
        globals()['SECCION'] = '[B/servidor] '
        pagina = navegador.new_page()
        regresion(pagina, navegador, base, con_sin_red=False)
        pagina.close()

        print('--- Sección C: U02B buscador de fotografías ---')
        globals()['SECCION'] = '[C/U02B] '
        u02b(navegador, base)

        print('--- Sección D: guiones de instalación y arranque ---')
        globals()['SECCION'] = '[D/instalación] '
        ok, detalle = guiones(base)
        check('12 Guiones de instalación y arranque completos', ok, detalle)

        print('--- Sección E: medición con productos reales del catálogo ---')
        globals()['SECCION'] = '[E/medición] '
        # Servicio aparte y recién estrenado: la medición no usa respuestas
        # guardadas de pruebas anteriores.
        puerto_med = puerto_libre()
        servidor_med = arrancar_servidor(puerto_med)
        base_med = 'http://127.0.0.1:%d/' % puerto_med
        proc = subprocess.run(
            [str(root / '.venv/bin/python'), str(root / 'medir_lote.py'),
             '--url', base_med.rstrip('/'), '--n', '10', '--json'],
            capture_output=True, text=True, cwd=str(root), timeout=1800)
        servidor_med.terminate()
        medicion = json.loads(proc.stdout)
        informe = medicion['catalogo']
        generico = medicion['generico']
        print('Con la consulta del catálogo:')
        print('  productos consultados: %(consultados)d' % informe)
        print('  con resultados: %(con_resultados)d' % informe)
        print('  coincidencia exacta verificable: %(coincidencia_exacta)d' % informe)
        print('  sin resultados: %(sin_resultados)d' % informe)
        print('  tiempo total: %(tiempo_total_s).2f s' % informe)
        for det in informe['detalle']:
            print('  %-8s %-40s resultados=%-3d %s' % (
                det['clave'], det['descripcion'][:40], det['resultados'],
                ('errores: ' + '; '.join(det['errores'])) if det['errores'] else ''))
        print('Con una consulta genérica por categoría:')
        print('  con resultados: %(con_resultados)d de %(consultados)d' % generico)
        print('  tiempo total: %(tiempo_total_s).2f s' % generico)
        for det in generico['detalle'][:4]:
            print('  %-8s consulta=%-24s resultados=%-3d ej=%s' % (
                det['clave'], det['consulta'], det['resultados'], det['ejemplos']))
        check('14 Medición con 10 productos reales del catálogo',
              informe['consultados'] == 10 and informe['tiempo_total_s'] > 0,
              'con resultados=%d exactos=%d aproximados=%d sin=%d' % (
                  informe['con_resultados'], informe['coincidencia_exacta'],
                  informe['resultados_aproximados'], informe['sin_resultados']))

        servidor.terminate()
        navegador.close()

    print('')
    if fallos:
        print('QA con %d fallo(s): %s' % (len(fallos), fallos))
        sys.exit(1)
    print('QA: todo PASS')
