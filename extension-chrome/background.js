/* Veriux · service worker (Manifest V3).
   El estado de sesión vive en chrome.storage.session para sobrevivir a la
   suspensión del worker. Los bytes de la imagen NO se descargan aquí: se
   piden al servicio local Veriux (/api/imagen), que ya valida destino,
   tamaño y contenido. La extensión solo pide permisos a 127.0.0.1. */
'use strict';

const MENÚ = 'veriux-enviar';

/* ------------------------------------------------------- estado */
async function estado() {
  const s = await chrome.storage.session.get('sesion');
  return s.sesion || null;
}
async function guardarResultado(res) {
  await chrome.storage.session.set({ resultado: res });
  const p = await chrome.runtime.getContexts ?
    (await chrome.runtime.getContexts({ contextTypes: ['POPUP'] })) : [];
  if (p && p.length) { /* el popup se refresca solo al abrirse */ }
}

/* ----------------------------------------------------- menú */
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENÚ,
    title: 'Enviar a Veriux',
    contexts: ['image'],
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== MENÚ) return;
  const sesion = await estado();
  const destino = sesion && sesion.activo ? sesion : null;
  await chrome.storage.session.set({
    seleccion: {
      srcUrl: info.srcUrl || '',
      pageUrl: (tab && tab.url) || info.pageUrl || '',
      tabId: tab ? tab.id : null,
      opId: crypto.randomUUID(),
      sesionId: sesion ? sesion.id : null,
      destino: destino ? { clave: destino.clave, descripcion: destino.descripcion, consulta: destino.consulta } : null,
      en_lote: !!sesion && sesion.activo && !!tab && sesion.tabId === tab.id,
      momento: Date.now(),
    },
  });
  try { chrome.action.openPopup(); } catch (_) { /* sin ventana: Vero abre el ícono */ }
});

/* ------------------------------------------ sesión de lote */
/* La bandeja de Veriux envía la lista; el worker la guarda y abre
   Google Imágenes en UNA pestaña administrada. */
chrome.runtime.onMessage.addListener((msg, _rem, responder) => {
  (async () => {
    if (msg && msg.tipo === 'lote-iniciar') {
      const previa = await estado();
      const sesion = {
        id: crypto.randomUUID(),
        activo: true,
        pausado: false,
        productos: msg.productos || [],
        indice: msg.indice || 0,
        tabId: null,
        servido: 0, reusado: 0, omitido: 0, errores: 0,
        pendientes: msg.productos.length,
        creado: Date.now(),
      };
      await chrome.storage.session.set({ sesion });
      await abrirBusqueda(sesion);
      responder({ ok: true, sesion });
    } else if (msg && msg.tipo === 'lote-estado') {
      responder({ ok: true, sesion: await estado() });
    } else if (msg && msg.tipo === 'lote-avanzar') {
      const sesion = await estado();
      if (!sesion || !sesion.activo) return responder({ ok: false });
      responder(await abrirBusqueda(sesion));
    } else if (msg && msg.tipo === 'lote-omitir') {
      const sesion = await estado();
      if (!sesion) return responder({ ok: false });
      sesion.omitado++;
      sesion.pendientes--;
      sesion.indice++;
      await chrome.storage.session.set({ sesion });
      responder(await abrirBusqueda(sesion));
    } else if (msg && msg.tipo === 'lote-anterior') {
      const sesion = await estado();
      if (!sesion || sesion.indice === 0) return responder({ ok: false });
      sesion.indice--;
      sesion.pendientes++;
      await chrome.storage.session.set({ sesion });
      responder(await abrirBusqueda(sesion));
    } else if (msg && msg.tipo === 'lote-guardado') {
      const sesion = await estado();
      if (!sesion) return responder({ ok: false });
      if (msg.reusado) sesion.reusado++; else sesion.servido++;
      sesion.pendientes--;
      sesion.indice++;
      await chrome.storage.session.set({ sesion });
      responder(await abrirBusqueda(sesion));
    } else if (msg && msg.tipo === 'lote-buscar-de-nuevo') {
      const sesion = await estado();
      if (!sesion) return responder({ ok: false });
      responder(await abrirBusqueda(sesion, msg.consulta));
    } else if (msg && msg.tipo === 'lote-pausar') {
      const sesion = await estado();
      if (sesion) { sesion.pausado = true; await chrome.storage.session.set({ sesion }); }
      responder({ ok: true, sesion });
    } else if (msg && msg.tipo === 'lote-continuar') {
      const sesion = await estado();
      if (sesion) { sesion.pausado = false; await chrome.storage.session.set({ sesion }); }
      responder({ ok: true, sesion });
    } else if (msg && msg.tipo === 'lote-cancelar') {
      const sesion = await estado();
      if (sesion) {
        sesion.activo = false;
        if (sesion.tabId != null) {
          try { await chrome.tabs.remove(sesion.tabId); } catch (_) {}
        }
        await chrome.storage.session.set({ sesion, sesion_cerrada: sesion });
        await chrome.storage.session.remove('sesion');
      }
      responder({ ok: true });
    }
  })();
  return true; // respuesta asíncrona
});

async function abrirBusqueda(sesion, consultaAlternativa) {
  if (!sesion.activo || sesion.pausado) return { ok: true, sesion, pausado: true };
  while (sesion.indice < sesion.productos.length &&
         sesion.productos[sesion.indice].con_foto) {
    sesion.reusado++;  // ya tiene fotografía: se cuenta y se salta
    sesion.indice++;
  }
  if (sesion.indice >= sesion.productos.length) {
    sesion.activo = false;
    sesion.terminado = true;
    await chrome.storage.session.set({ sesion, sesion_cerrada: sesion });
    await chrome.storage.session.remove('sesion');
    return { ok: true, sesion, terminado: true };
  }
  const producto = sesion.productos[sesion.indice];
  sesion.clave = producto.clave;
  sesion.descripcion = producto.descripcion;
  sesion.consulta = consultaAlternativa || producto.consulta;
  sesion.confirmada = false;
  sesion.opId = crypto.randomUUID();
  await chrome.storage.session.set({ sesion });
  const url = 'https://www.google.com/search?tbm=isch&q=' +
    encodeURIComponent(sesion.consulta) + '&udm=2';
  try {
    if (sesion.tabId != null) {
      await chrome.tabs.update(sesion.tabId, { url, active: true });
    } else {
      const tab = await chrome.tabs.create({ url, active: true });
      sesion.tabId = tab.id;
      await chrome.storage.session.set({ sesion });
    }
  } catch (_) {
    const tab = await chrome.tabs.create({ url, active: true });
    sesion.tabId = tab.id;
    await chrome.storage.session.set({ sesion });
  }
  return { ok: true, sesion };
}
