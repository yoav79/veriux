/* Popup de la extensión Veriux. Español de México. Sin telemetría.
   El lote vive en el servicio local (FastAPI + SQLite): este popup es un
   CLIENTE de /api/ext/lote/* y no guarda copia del estado del lote. En el
   navegador solo quedan el token de vinculación, el puerto, la imagen
   seleccionada y la pestaña de búsqueda.
   Toda operación requiere el token de vinculación guardado en
   chrome.storage.local; los bytes de la imagen los descarga y valida el
   servicio local Veriux (/api/imagen → /api/ext/lote/.../captura). */
'use strict';

/* Puerto del servicio: guardado en localStorage del popup (persistente por
   origen de extensión). Veriux usa 8765 por defecto. */
let BASE = 'http://127.0.0.1:' + (localStorage.getItem('puerto') || '8765');
const el = id => document.getElementById(id);

el('puerto').value = localStorage.getItem('puerto') || '8765';
el('btn_puerto').onclick = () => {
  const p = String(parseInt(el('puerto').value, 10) || 8765);
  localStorage.setItem('puerto', p);
  BASE = 'http://127.0.0.1:' + p;
  refrescar();
};

let token = '';
let lote = null;          // estado del servidor (única fuente de verdad)
let seleccion = null;     // imagen elegida con clic derecho
let confirmado = false;   // confirmación humana de esta fotografía

/* ------------------------------------------------------ conexión */
async function api(ruta, opciones = {}) {
  opciones.headers = Object.assign({'x-veriux-token': token},
    opciones.headers || {});
  const r = await fetch(BASE + ruta, opciones);
  const cuerpo = await r.json().catch(() => ({}));
  return {ok: r.ok, status: r.status, cuerpo};
}

async function verificarConexion() {
  try {
    const r = await fetch(BASE + '/api/estado');
    if (!r.ok) throw 0;
    el('cx_punto').className = 'punto on';
    el('cx_texto').textContent = 'Veriux está conectado';
    const v = await chrome.storage.local.get('token');
    if (!v.token) { el('vinculo').hidden = false; el('btn_desvincular').hidden = true; }
    else { el('btn_desvincular').hidden = false; token = v.token; return true; }
  } catch (_) {
    el('cx_punto').className = 'punto off';
    el('cx_texto').textContent = 'Abre Veriux para continuar';
  }
  return false;
}

el('btn_vincular').onclick = async () => {
  const t = el('token').value.trim();
  const r = await api('/api/ext/vincular', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({token: t}),
  });
  el('vinc_msg').textContent = r.ok ? '' : (r.cuerpo.error || 'Código incorrecto.');
  if (r.ok) {
    token = t;
    await chrome.storage.local.set({token: t});
    el('vinculo').hidden = true;
    el('btn_desvincular').hidden = false;
    refrescar();
  }
};
el('btn_desvincular').onclick = async () => {
  try { await api('/api/ext/revocar', {method: 'POST', body: '{}',
    headers: {'Content-Type': 'application/json'}}); } catch (_) {}
  await chrome.storage.local.remove('token');
  token = '';
  el('vinculo').hidden = false;
  el('btn_desvincular').hidden = true;
  el('cx_texto').textContent = 'Extensión desvinculada. Copia el código nuevo desde Veriux.';
};

/* ------------------------------------------------------------ lote */
const ESTADOS_VIVOS = ['READY', 'ACTIVE', 'PAUSED'];

function enLote() {
  return !!(lote && ESTADOS_VIVOS.indexOf(lote.estado) >= 0);
}
function productoActual() {
  const r = (lote && lote.resumen) || {};
  return r.producto_actual || null;
}
function nota(txt) {
  const e = el('lote_resumen');
  if (e) e.textContent = txt || '';
}

/* Recupera el lote vigente del servidor (SQLite es la autoridad). */
async function recuperarLote() {
  const r = await api('/api/ext/lote/vigente');
  if (!r.ok) { lote = null; return; }
  lote = r.cuerpo.lote || null;
}

/* Abre Google Imágenes para una consulta en la pestaña de búsqueda. */
async function abrirBusqueda(consulta) {
  const url = 'https://www.google.com/search?tbm=isch&q=' +
    encodeURIComponent(consulta || '') + '&udm=2';
  const s = await chrome.storage.session.get('tab');
  if (s.tab != null) {
    try {
      await chrome.tabs.update(s.tab, {url: url, active: true});
      return;
    } catch (_) { /* la pestaña ya no existe: se abre otra */ }
  }
  const tab = await chrome.tabs.create({url: url, active: true});
  await chrome.storage.session.set({tab: tab.id});
}

/* Siguiente producto del lote: el servidor marca SEARCHING y devuelve el
   que toca; si ya había uno en búsqueda devuelve el mismo (un doble clic
   no avanza dos posiciones). */
async function siguienteProducto(abrir) {
  if (!lote) return;
  if (lote.estado === 'READY') {
    const r = await api('/api/ext/lote/' + lote.lote_id + '/iniciar',
      {method: 'POST'});
    if (!r.ok) { nota(r.cuerpo.error || 'No se pudo iniciar la búsqueda.'); return; }
    lote = r.cuerpo;
  }
  const r = await api('/api/ext/lote/' + lote.lote_id + '/siguiente',
    {method: 'POST'});
  if (!r.ok) { nota(r.cuerpo.error || 'No se pudo continuar la búsqueda.'); return; }
  const p = r.cuerpo.producto;
  await recuperarLote();
  if (!p) {
    nota('La búsqueda terminó. Regresa a Veriux para aprobar las fotografías.');
    return;
  }
  nota('Producto en búsqueda: ' + p.clave + ' · ' + (p.descripcion || ''));
  if (abrir !== false) await abrirBusqueda(p.consulta || p.clave);
  pintarSesion();
}

/* ------------------------------------------------------------ pintado */
function pintarSesion() {
  const seccion = el('sesion');
  if (!lote) { seccion.hidden = true; el('individual').hidden = !seleccion; return; }
  seccion.hidden = false;
  const r = lote.resumen || {};
  const p = productoActual();
  const cerrados = r.cerrados || 0;
  const total = r.total || 0;
  el('lote_progreso').textContent = 'Progreso: ' + cerrados + ' de ' + total +
    ' · Capturadas: ' + (r.capturados || 0) +
    ' · Omitidas: ' + (r.omitidos || 0) +
    (lote.estado === 'PAUSED' ? ' · En pausa' : '');
  el('lote_actual').textContent = p ?
    ('Producto actual: ' + p.clave + ' · ' + (p.descripcion || '')) :
    'No queda ningún producto por buscar.';
  const terminado = !enLote();
  const activo = lote.estado === 'ACTIVE';
  el('btn_buscar').hidden = terminado;
  el('btn_buscar').textContent = lote.estado === 'READY' ?
    'Comenzar búsqueda' : 'Abrir Google Imágenes';
  el('btn_confirmar').hidden = !activo || !seleccion;
  el('btn_confirmar').disabled = !seleccion || confirmado;
  el('btn_capturar').hidden = !activo || !seleccion;
  el('btn_capturar').disabled = !seleccion || !confirmado;
  el('btn_repetir').hidden = terminado || !p;
  el('btn_omitir').hidden = !activo || !p;
  el('btn_pausar').hidden = lote.estado !== 'ACTIVE';
  el('btn_continuar').hidden = lote.estado !== 'PAUSED';
  el('btn_cancelar').hidden = !enLote();
  if (terminado) {
    nota(lote.estado === 'CANCELLED' ? 'La búsqueda fue cancelada.' :
      'La búsqueda terminó. Regresa a Veriux para aprobar las fotografías.');
  }
  /* la captura individual (fuera del lote) solo aparece sin búsqueda viva */
  el('individual').hidden = enLote() || !seleccion;
}

async function pintarSeleccion() {
  const s = await chrome.storage.session.get('seleccion');
  seleccion = s.seleccion || null;
  if (!seleccion) {
    el('sin_seleccion').hidden = false;
    el('seleccion_vista').hidden = true;
    confirmado = false;
    return;
  }
  el('sin_seleccion').hidden = true;
  const vista = enLote() ? el('sel_img') : el('ind_img');
  const info = enLote() ? el('sel_info') : el('ind_info');
  el('seleccion_vista').hidden = !enLote();
  try {
    let blob;
    if (seleccion.srcUrl.startsWith('data:') ||
        seleccion.srcUrl.startsWith('blob:')) {
      /* data: y blob: son locales del navegador: NO pasan por la red ni por
         Veriux. Se leen directamente (fetch los soporta en el popup). */
      const respuesta = await fetch(seleccion.srcUrl);
      if (!respuesta.ok) throw new Error('origen no accesible');
      blob = await respuesta.blob();
      vista.src = seleccion.srcUrl;
    } else {
      /* los bytes bajan por Veriux: valida destino, tamaño y firma real */
      const completa = await fetch(BASE + '/api/imagen?url=' +
        encodeURIComponent(seleccion.srcUrl));
      if (!completa.ok) {
        throw new Error((await completa.json().catch(() => ({}))).error || 'error');
      }
      blob = await completa.blob();
      vista.src = URL.createObjectURL(blob);
    }
    const dim = await medir(blob);
    seleccion.blob = blob;
    const baja = Math.max(dim.w, dim.h) < 640;
    info.textContent = 'Resolución real: ' + dim.w + '×' + dim.h + ' px · ' +
      (blob.size / 1024).toFixed(0) + ' KB' +
      (baja ? ' · ⚠ Esta fotografía tiene baja resolución' : '') +
      ' · Origen: ' + (seleccion.pageUrl || 'desconocido').slice(0, 80);
    if (!enLote()) el('individual').hidden = false;
  } catch (e) {
    info.textContent = 'No se pudo obtener la imagen (' + e.message + '). ' +
      'Alternativas: copiar y pegar en Veriux, subir la fotografía desde el disco o abrir la página original.';
    el('btn_guardar').disabled = true;
    el('btn_capturar').disabled = true;
    return;
  }
  if (!enLote()) {
    const productos = await productosVeriux();
    const lista = el('ind_claves');
    lista.innerHTML = '';
    for (const pr of productos) {
      const o = document.createElement('option');
      o.value = pr.clave;
      lista.appendChild(o);
    }
    if (!el('ind_producto').value && productos.length) {
      el('ind_producto').value = productos[0].clave;
    }
    el('btn_guardar').disabled = false;
  }
}

/* Productos disponibles como destino de una captura individual: los del
   lote vigente (el servidor los conserva aunque la extensión no los
   tenga guardados). */
async function productosVeriux() {
  if (!lote) return [];
  return (lote.productos || []).map(p => ({
    clave: p.clave, descripcion: p.descripcion || ''}));
}

async function medir(blob) {
  const url = URL.createObjectURL(blob);
  try {
    const im = new Image();
    im.src = url;
    await im.decode();
    return {w: im.naturalWidth, h: im.naturalHeight};
  } finally { URL.revokeObjectURL(url); }
}

/* ---------------------------------------------------------- acciones */
el('btn_buscar').onclick = () => siguienteProducto(true);
el('btn_pausar').onclick = async () => {
  const r = await api('/api/ext/lote/' + lote.lote_id + '/pausar', {method: 'POST'});
  if (r.ok) lote = r.cuerpo;
  await refrescar();
};
el('btn_continuar').onclick = async () => {
  const r = await api('/api/ext/lote/' + lote.lote_id + '/continuar', {method: 'POST'});
  if (r.ok) lote = r.cuerpo;
  await refrescar();
};
el('btn_cancelar').onclick = async () => {
  await api('/api/ext/lote/' + lote.lote_id + '/cancelar', {method: 'POST'});
  await chrome.storage.session.remove('seleccion');
  await refrescar();
};
el('btn_omitir').onclick = async () => {
  const p = productoActual();
  if (!p) return;
  const r = await api('/api/ext/lote/' + lote.lote_id + '/omitir', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({clave: p.clave}),
  });
  if (r.ok) lote = r.cuerpo;
  await refrescar();
  await siguienteProducto(true);
};
el('btn_repetir').onclick = async () => {
  const p = productoActual();
  if (!p) return;
  const c = prompt('Consulta para ' + p.clave + ':', p.consulta || '');
  if (c == null || !c.trim()) return;
  const r = await api('/api/ext/lote/' + lote.lote_id + '/consulta', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({clave: p.clave, consulta: c.trim()}),
  });
  if (!r.ok) { nota(r.cuerpo.error || 'No se pudo cambiar la consulta.'); return; }
  await refrescar();
  await siguienteProducto(true);
};

/* Confirmación humana de la fotografía elegida (no se guarda sola). */
el('btn_confirmar').onclick = () => {
  confirmado = true;
  pintarSesion();
  const info = enLote() ? el('sel_info') : el('ind_info');
  info.textContent += ' · Confirmada; ya puedes guardarla.';
};

/* Guardar la fotografía en el lote: el servidor la guarda en la biblioteca
   PENDIENTE de aprobación y marca el producto CAPTURED. */
el('btn_capturar').onclick = async () => {
  const p = productoActual();
  if (!lote || !p || !seleccion || !seleccion.blob) return;
  el('btn_capturar').disabled = true;
  const r = await api('/api/ext/lote/' + lote.lote_id + '/captura', {
    method: 'POST',
    body: seleccion.blob,
    headers: {
      'Content-Type': 'application/octet-stream',
      'x-veriux-clave': p.clave,
      'x-veriux-operacion': seleccion.opId || '',
      'x-veriux-nombre': 'captura-extension',
      'x-veriux-descripcion': p.descripcion || p.clave,
      'x-veriux-url': seleccion.pageUrl || '',
    },
  });
  if (!r.ok) {
    (enLote() ? el('sel_info') : el('ind_info')).textContent = 'No se pudo guardar: ' +
      (r.cuerpo.error || 'error del servicio.');
    el('btn_capturar').disabled = false;
    return;
  }
  await chrome.storage.session.remove('seleccion');
  seleccion = null;
  confirmado = false;
  await refrescar();
  /* avanza solo al siguiente producto */
  await siguienteProducto(true);
};

/* Captura individual (fuera del lote): guarda en la biblioteca. */
async function guardarIndividual() {
  if (!seleccion || !seleccion.blob) return;
  const clave = String(el('ind_producto').value || '').trim();
  if (!clave) {
    el('ind_estado').textContent = 'Elige el producto de destino.';
    return;
  }
  el('btn_guardar').disabled = true;
  el('ind_estado').textContent = 'Guardando en la biblioteca…';
  const r = await api('/api/ext/guardar', {
    method: 'POST',
    body: seleccion.blob,
    headers: {
      'Content-Type': 'application/octet-stream',
      'x-veriux-clave': clave,
      'x-veriux-descripcion': clave,
      'x-veriux-nombre': 'captura-extension',
      'x-veriux-url': seleccion.pageUrl || '',
      'x-veriux-operacion': seleccion.opId || '',
    },
  });
  const mensaje = r.ok
    ? 'Fotografía guardada. Queda pendiente de tu aprobación en Veriux.'
    : 'Error: ' + (r.cuerpo.error || 'no se guardó.');
  el('ind_estado').textContent = mensaje;
  el('ind_info').textContent = mensaje;
  if (!r.ok) { el('btn_guardar').disabled = false; return; }
  await chrome.storage.session.remove('seleccion');
  seleccion = null;
}
el('btn_guardar').onclick = guardarIndividual;

el('btn_otra').onclick = async () => {
  await chrome.storage.session.remove('seleccion');
  seleccion = null;
  confirmado = false;
  el('ind_estado').textContent = 'Selecciona otra imagen';
  await refrescar();
};
el('btn_abrir').onclick = () => {
  if (seleccion && seleccion.pageUrl) chrome.tabs.create({url: seleccion.pageUrl});
};

/* ------------------------------------------------------------ arranque */
async function refrescar() {
  const conectado = await verificarConexion();
  if (!conectado) { el('sin_seleccion').hidden = false; return; }
  await recuperarLote();
  await pintarSeleccion();
  pintarSesion();
}
refrescar();
