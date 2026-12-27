/* Veriux · service worker (Manifest V3).
   El estado del lote vive en el servicio local (FastAPI + SQLite): la
   extensión es CLIENTE, no dueña del estado (ADR-010). Aquí no se guarda
   ni una copia del lote: solo lo que el navegador necesita entre ventanas,
   la imagen seleccionada con clic derecho y la pestaña de búsqueda abierta.
   Los bytes de la imagen NO se descargan aquí: se piden al servicio local
   Veriux (/api/imagen), que ya valida destino, tamaño y contenido. */
'use strict';

const MENÚ = 'veriux-enviar';

/* ------------------------------------------------------- menú */
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENÚ,
    title: 'Enviar a Veriux',
    contexts: ['image'],
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== MENÚ) return;
  /* opId: identificador de operación. La captura es idempotente por este
     identificador en el servidor: reintentar la misma fotografía no duplica
     efectos. */
  await chrome.storage.session.set({
    seleccion: {
      srcUrl: info.srcUrl || '',
      pageUrl: info.pageUrl || (tab && tab.url) || '',
      tabId: tab ? tab.id : null,
      opId: crypto.randomUUID(),
      momento: Date.now(),
    },
  });
  try { chrome.action.openPopup(); } catch (_) { /* sin ventana: Vero abre el ícono */ }
});
