# RUN_REPORT · U02B

- **Unidad:** U02B — Buscador de fotografías por clave y por lote.
- **Estado:** PASS en Linux (Chromium/Playwright, 44 comprobaciones en 5 secciones). **Windows y Edge sin probar: pendiente.** No se marca PASS en Windows.
- **Repositorio:** `https://github.com/yoav79/veriux` (rama `main`).

## Qué resuelve

Antes, obtener la fotografía de cada clave era un trabajo manual: buscar en Google, descargar, recortar y cargar. U02B deja la búsqueda dentro de la página, con búsqueda por clave, búsqueda de las diez en lote, alternativas cuando no hay resultados y carga desde el portapapeles. La fotografía buscada entra por el mismo camino que una fotografía subida, con la misma regla: **cambiar la foto reinicia la confirmación comercial**.

## Implementado

1. **Buscador por clave**: cada publicación tiene su botón **Buscar foto**; se escribe la consulta en español o inglés y se elige entre las miniaturas con su origen y licencia.
2. **Búsqueda en lote** de las diez publicaciones con avance visible (*va 3 de 10*) y **cancelación** en caliente.
3. **Sin resultados**: mensaje claro, consulta de la que se probó y alternativas (otras fuentes con la consulta ya escrita, búsqueda manual y carga desde el portapapeles).
4. **Selección y reemplazo**: se puede cambiar de fotografía tantas veces como haga falta; el estado de la publicación y el aviso de "sin guardar" se actualizan.
5. **Servicio local opcional** (`servidor/`, FastAPI): busca en Wikimedia Commons con licencia libre, cachea en memoria, respeta el ritmo del proveedor (semáforo de 3 y 1 petición por segundo) y **vuelve a servir la imagen desde el mismo origen** para que el lienzo no se manche y el PNG salga limpio.
6. **Seguridad de descarga**: destino público (sin redes privadas, redirecciones una por una), firma real del archivo, límites de tamaño y dimensiones, validación con Pillow y agente de usuario con contacto (política de Wikimedia).
7. **Sin servicio no hay caída**: `ABRIR.html` sigue funcionando en modo archivo; el buscador avisa y quedan las alternativas manuales.
8. **Medición de eficacia** con productos reales del catálogo (`medir_lote.py`).

## Archivos

- `servidor/app.py`, `servidor/consulta.py`, `servidor/seguridad.py`, `servidor/proveedores/` (`base`, `commons`, `externos`, `manual`, `registro`) — **nuevos**: servicio de búsqueda y validación de imágenes.
- `buscador.js`, `buscador.css` — **nuevos**: panel de búsqueda, lote, cancelación y alternativas.
- `ABRIR.html` — panel de búsqueda, botón *Buscar foto* por publicación y enganche del buscador.
- `instalar.sh`, `instalar.bat`, `iniciar.sh`, `iniciar.bat`, `requirements.txt` — **nuevos**: instalación y arranque del servicio.
- `QA.py` — ampliado: sección C (U02B, 11 comprobaciones), sección D (guiones) y sección E (medición).
- `medir_lote.py` — ampliado: medición por catálogo y por categoría.
- `ADR.md` (ADR-007), `GUIA_VERO.md`, `INICIO.md`, `README.md`, `ROADMAP.md`, `RUN_REPORT.md` — documentación actualizada.
- `productos.js`, `actualizar.py`, `logo.webp` — **sin cambios** (catálogo original intacto).

## Pruebas ejecutadas

`python QA.py` con Chromium (Playwright, Linux), datos ficticios. **44 comprobaciones, todas PASS**, más el informe de medición de la sección E.

| Sección | Comprobaciones | Resultado |
|---|---|---|
| A · Regresión U01/U02 en modo archivo (sin servidor) | 16 | PASS |
| B · La misma regresión servida por el servicio local | 16 | PASS |
| C · U02B buscador de fotografías | 11 | PASS |
| D · Guiones de instalación y arranque | 1 | PASS |
| E · Medición con productos reales del catálogo | 0 (informe de medición) | PASS |

Detalle de la sección C (U02B):

| # | Prueba | Resultado |
|---|---|---|
| 01 | Búsqueda individual con resultados reales | PASS (8 resultados) |
| 02 | Seleccionar una fotografía la aplica a la publicación | PASS |
| 03 | Reemplazar la fotografía con otra búsqueda | PASS |
| 04 | La aprobación comercial se reinicia al cambiar la foto | PASS |
| 05 | Búsqueda por lote de 10 publicaciones | PASS (10 grupos) |
| 06 | Cancelar la búsqueda en curso | PASS |
| 07 | Mensaje claro y alternativas cuando no hay resultados | PASS |
| 08 | Los proveedores externos entregan un enlace con la consulta | PASS |
| 09 | Cargar una fotografía desde el portapapeles | PASS |
| 10 | Exportar PNG 1080 × 1920 con la fotografía buscada | PASS (1.3 MB) |
| 11 | Sin errores de JavaScript en la consola | PASS |

Guardrails: sintaxis JS validada (`node --check`), sintaxis Python validada (`py_compile`), consola del navegador sin errores, sin recursos externos en el modo archivo, logo incrustado verificado, sin residuos de depuración.

## Medición de eficacia (sección E)

Con la consulta que sale del catálogo (marca, modelo, color, presentación), en servicio recién estrenado:

| Métrica | Valor |
|---|---|
| Productos consultados | 10 |
| Con resultados | 0 |
| Coincidencia exacta verificable | 0 |
| Tiempo total | 15.1 s |

Con una consulta genérica por categoría (`folder`, `highlighter marker`, `whiteboard marker`, `ballpoint pen`): **9 de 10 con resultados, ninguno del producto concreto** (por ejemplo, `Folder-dynamic-clay.png`).

**Lectura:** el buscador automático sirve para parejas de papelería y material genérico, pero **no encuentra la fotografía del producto del catálogo**. La fotografía real sigue siendo trabajo de Vero (o una fotografía del proveedor). El valor de U02B está en la búsqueda por lote, en las alternativas y en el portapapeles: quita pasos, no elimina el criterio comercial.

## Pendientes

- **Windows y Edge sin probar.** El servicio local, `instalar.bat` e `iniciar.bat` están escritos pero sin ejecutar en Windows: no se puede marcar PASS en Windows.
- Prueba en campo con el catálogo completo (10 búsquedas reales y cronómetro de preparación).
- Ampliar la fuente de archivos libres (hoy solo Wikimedia Commons).

## Riesgos

| Riesgo | Mitigación en esta unidad |
|---|---|
| Las fotos aproximadas se toman por la foto del producto | Cada resultado muestra su origen y licencia; la fotografía real la confirma Vero; la confirmación se reinicia al cambiar la foto. |
| El servicio se cae o no hay red | Aviso claro y paso a búsqueda manual o portapapeles; el modo archivo sigue completo. |
| Envejecimiento del proveedor (cambio de API o de política de uso) | La búsqueda está detrás de una interfaz de proveedores (`servidor/proveedores/`); se puede sumar o cambiar una fuente sin tocar la página. |
| Consumo de memoria con fotografías grandes | El servicio limita tamaño y dimensiones; el navegador reduce a 1600 px y libera al borrar. |
| Imagen ajena que mancha el lienzo | El servicio sirve la imagen desde el mismo origen. |
| Ritmo del proveedor (bloqueos por exceso de peticiones) | Semáforo de 3, 1 petición por segundo, caché en memoria y agente con contacto. |

## Historial

- U01 · Plantilla vertical 1080 × 1920 — PASS en Linux.
- U02 · Bandeja de 10 publicaciones — PASS en Linux (16 pruebas). Windows pendiente.
- U02B · Buscador de fotografías — PASS en Linux (44 comprobaciones). Windows pendiente.
