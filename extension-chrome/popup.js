/* Popup de la extensión Veriux. Español de México. Sin telemetría.
   Toda operación requiere el token de vinculación guardado en
   chrome.storage.local; los bytes de la imagen los descarga y valida el
   servicio local Veriux (/api/imagen → /api/ext/guardar). */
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
let sesion = null;
let seleccion = null;

/* ------------------------------------------------------ conexión */async function api(ruta, opciones = {}) {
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

/* ---------------------------------------------- sesión / lote */
async function pedir(mensaje) {
  return new Promise(res => chrome.runtime.sendMessage(mensaje, res));
}

function pintarSesion() {
  const terminada = sesion ? (sesion.terminado || sesion.sesion_cerrada_guardada) : false;
  el('sesion').hidden = !sesion && !terminada;
  if (!sesion) {
    const c = null;
    el('lote_resumen').textContent = '';
    return;
  }
  const total = sesion.productos.length;
  const hechos = sesion.servido + sesion.reusado + sesion.omitado;
  el('lote_progreso').textContent =
    'Progreso: ' + hechos + ' de ' + total +
    (sesion.pausado ? ' · En pausa' : '');
  if (sesion.terminado) {
    el('lote_resumen').textContent = 'Búsqueda terminada. Procesados: ' + total +
      ' · Fotografías incorporadas: ' + sesion.servido +
      ' · Reutilizadas: ' + sesion.reusado +
      ' · Omitidas: ' + sesion.omitado +
      ' · Pendientes: ' + sesion.pendientes +
      ' · Errores: ' + sesion.errores +
      '. Regresa a Veriux para aprobarlas.';
    ocultarBotones();
    return;
  }
  const p = sesion.productos[sesion.indice];
  el('lote_actual').textContent = p ?
    ('Producto actual: ' + p.clave + ' · ' + p.descripcion) : '';
  el('btn_confirmar').hidden = !(seleccion && seleccion.en_lote === true) ||
    (sesion && sesion.confirmada);
  el('btn_confirmar').disabled = !seleccion ||
    !(seleccion.destino && seleccion.destino.clave === sesion.clave);
  el('btn_repetir').hidden = false;
  el('btn_omitir').hidden = false;
  el('btn_anterior').hidden = sesion.indice === 0;
  el('btn_pausar').hidden = sesion.pausado;
  el('btn_continuar').hidden = !sesion.pausado;
  el('btn_cancelar').hidden = false;
}

function ocultarBotones() {
  ['btn_confirmar','btn_repetir','btn_omitir','btn_anterior','btn_pausar',
   'btn_continuar','btn_cancelar'].forEach(id => el(id).hidden = true);
}

/* Confirmar la fotografía para el producto actual de la sesión. */
el('btn_confirmar').onclick = async () => {
  if (!sesion || !sesion.activo) return;
  sesion.confirmada = true;
  await chrome.storage.session.set({sesion});
  pintarSesion();
  if (seleccion) {
    seleccion.destino = {clave: sesion.clave,
      descripcion: sesion.descripcion, consulta: sesion.consulta};
    seleccion.en_lote = true;
    await chrome.storage.session.set({seleccion});
  }
  el('sel_info').textContent = 'Fotografía confirmada para ' + sesion.clave +
    '. Ahora «Guardar en biblioteca».';
};

el('btn_pausar').onclick = async () => { sesion = (await pedir({tipo:'lote-pausar'})).sesion; pintarSesion(); };
el('btn_continuar').onclick = async () => { sesion = (await pedir({tipo:'lote-continuar'})).sesion; pintarSesion(); };
el('btn_cancelar').onclick = async () => { await pedir({tipo:'lote-cancelar'}); sesion = null; pintarSesion(); };
el('btn_omitir').onclick = async () => { sesion = (await pedir({tipo:'lote-omitir'})).sesion; seleccion = null; pintarSesion(); };
el('btn_anterior').onclick = async () => { sesion = (await pedir({tipo:'lote-anterior'})).sesion; pintarSesion(); };
el('btn_repetir').onclick = async () => {
  const c = prompt('Consulta para ' + sesion.clave + ':', sesion.consulta || '');
  if (c != null && c.trim()) sesion = (await pedir({tipo:'lote-buscar-de-nuevo', consulta: c.trim()})).sesion;
  pintarSesion();
};

/* ------------------------------------- captura individual / lote */
async function descargarImagen(srcUrl) {
  /* Los bytes bajan por Veriux: valida destino, tamaño y firma real.
     (El flujo real de descarga vive en pintarSeleccion.) */
  return null;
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

async function pintarSeleccion() {
  const s = await chrome.storage.session.get('seleccion');
  seleccion = s.seleccion || null;
  if (!seleccion) { el('sin_seleccion').hidden = sesion ? true : false; return; }
  el('sin_seleccion').hidden = true;
  const vista = sesion && sesion.activo ? el('sel_img') : el('ind_img');
  const info = sesion && sesion.activo ? el('sel_info') : el('ind_info');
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
      const respuesta = await fetch(BASE + '/api/imagen?url=' +
        encodeURIComponent(seleccion.srcUrl) + '&max=320');
      if (!respuesta.ok) throw new Error((await respuesta.json()).error || 'error');
      blob = null; // se descarga completa abajo por Veriux (validación)
      vista.src = URL.createObjectURL(await respuesta.clone().blob());
      const completa = await fetch(BASE + '/api/imagen?url=' +
        encodeURIComponent(seleccion.srcUrl));
      blob = await completa.blob();
    }
    if (sesion && sesion.activo) {
      // En lote la vista de sesión muestra el producto actual y la vista
      // individual queda accesible para revisar y Guardar en biblioteca.
      el('individual').hidden = false;
      el('seleccion_vista').hidden = false;
    } else {
      el('seleccion_vista').hidden = true;
      el('individual').hidden = false;
    }
    const dim = await medir(blob);
    seleccion.blob = blob;
    const baja = Math.max(dim.w, dim.h) < 640;
    info.textContent = 'Resolución real: ' + dim.w + '×' + dim.h + ' px · ' +
      (blob.size/1024).toFixed(0) + ' KB' +
      (baja ? ' · ⚠ Esta fotografía tiene baja resolución' : '') +
      ' · Origen: ' + (seleccion.pageUrl || 'desconocido').slice(0, 80);
    if (sesion && sesion.activo && !sesion.confirmada) {
      info.textContent += ' · Producto pendiente de confirmación';
    }
    pintarSesion();
  } catch (e) {
    info.textContent = 'No se pudo obtener la imagen (' + e.message + '). ' +
      'Alternativas: copiar y pegar en Veriux, subir la fotografía desde el disco o abrir la página original.';
    el('individual').hidden = false;
    el('btn_guardar').disabled = true;
    return;
  }
  // producto de destino para el modo individual
  if (!(sesion && sesion.activo)) {
    const productos = await productosVeriux();
    const sel = el('ind_producto');
    sel.innerHTML = '';
    for (const p of productos) {
      const o = document.createElement('option');
      o.value = p.clave;
      o.textContent = p.clave + ' · ' + p.descripcion.slice(0, 40);
      sel.appendChild(o);
    }
    if (seleccion.destino) sel.value = seleccion.destino.clave;
    el('btn_guardar').disabled = productos.length === 0;
  }
}

async function productosVeriux() {
  /* Productos disponibles en la bandeja de Veriux (la sesión de lote los
     deposita en storage.session; en modo individual se usa el último lote
     registrado o la selección con destino explícito). */
  const s = await chrome.storage.session.get(['bandeja', 'sesion']);
  if (s.bandeja && s.bandeja.length) return s.bandeja;
  if (s.sesion && s.sesion.productos) return s.sesion.productos;
  return [];
}

async function guardar() {
  if (!seleccion || !seleccion.blob) return;
  const clave = (sesion && sesion.activo && sesion.confirmada) ? sesion.clave :
    (sesion && sesion.activo) ? '' : el('ind_producto').value;
  if (!clave) {
    el('ind_estado').textContent =
      'Confirma la fotografía para el producto actual antes de guardar.';
    return;
  }
  el('btn_guardar').disabled = true;
  el('sel_info').textContent = 'Guardando en la biblioteca…';
  el('ind_estado').textContent = 'Guardando en la biblioteca…';
  const r = await api('/api/ext/guardar', {
    method: 'POST',
    body: seleccion.blob,
    headers: {
      'Content-Type': 'application/octet-stream',
      'x-veriux-clave': clave,
      'x-veriux-descripcion': (seleccion.destino && seleccion.destino.descripcion) ||
        (sesion && sesion.descripcion) || clave,
      'x-veriux-nombre': 'captura-extension',
      'x-veriux-url': seleccion.pageUrl || '',
      'x-veriux-sesion': seleccion.sesionId || (sesion && sesion.id) || '',
      'x-veriux-operacion': seleccion.opId || '',
    },
  });
  const mensaje = r.ok
    ? 'Fotografía guardada. Queda pendiente de tu aprobación en Veriux.'
    : 'Error: ' + (r.cuerpo.error || 'no se guardó.');
  el('ind_estado').textContent = mensaje;
  el('sel_info').textContent = mensaje;
  if (!r.ok) { el('btn_guardar').disabled = false; return; }
  await chrome.storage.session.remove('seleccion');
  seleccion = null;
  if (sesion && sesion.activo) {
    sesion = (await pedir({tipo: 'lote-guardado'})).sesion;
    pintarSesion();
  }
}
el('btn_guardar').onclick = guardar;

el('btn_otra').onclick = async () => {
  el('individual').hidden = true;
  el('ind_estado').textContent = 'Selecciona otra imagen';
  await chrome.storage.session.remove('seleccion');
};
el('btn_abrir').onclick = () => {
  if (seleccion && seleccion.pageUrl) chrome.tabs.create({url: seleccion.pageUrl});
};

/* ------------------------------------------------------------ arranque */
async function refrescar() {
  const conectado = await verificarConexion();
  if (!conectado) { el('sin_seleccion').hidden = false; return; }
  const r = await pedir({tipo: 'lote-estado'});
  sesion = r.sesion || null;
  await pintarSeleccion();
  if (!sesion) el('sesion').hidden = true;
  pintarSesion();
}
refrescar();
