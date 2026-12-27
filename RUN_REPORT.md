# RUN_REPORT · U02C

- **Unidad:** U02C — Biblioteca permanente de fotografías.
- **Estado:** PASS en Linux (regresión completa U01/U02/U02B + 15 puntos de QA propios). **Windows sin probar: pendiente.** No se marca PASS en Windows.
- **Repositorio:** `https://github.com/yoav79/veriux` (rama `main`, commit local sin publicar).

## Qué resuelve

Las fotos aprobadas se guardan una sola vez en el equipo y se reutilizan sin internet y sin volver a buscarlas: la biblioteca es la fuente prioritaria de fotografías del sistema. Al elegir un producto en la bandeja, su fotografía principal aprobada se recupera automáticamente.

## Arquitectura

- **SQLite** (`sqlite3` de Python) + archivos en disco; nunca imágenes en Base64 en la base.
- **Directorio de datos fuera del código fuente** (no entra a Git): `%LOCALAPPDATA%/Veriux/` (Windows), `~/.local/share/veriux/` (Linux), configurable con `VERIUX_DATA_DIR`.
- Estructura: `veriux.db`, `imagenes/originales/` (intacto), `imagenes/procesadas/` (1600 px), `imagenes/miniaturas/` (320 px).
- Inicialización idempotente; una actualización de la aplicación nunca borra los datos.
- Servicio FastAPI local conservado (mismo middleware de origen/host); en `file://` la sección se desactiva con aviso claro y la bandeja sigue funcionando.

## Modelo de datos

- `fotos`: id, sha256 (único), formato, ancho, alto, bytes, archivos internos (original/miniatura/procesada), procedencia, url_origen, licencia, fecha de incorporación, aprobada, fecha de aprobación.
- `asociaciones`: id, foto_id, clave, descripción al asociar, nombre de archivo original, principal (una por clave), revisar, fecha, aprobación de la asociación. Una misma foto puede asociarse a varias claves cuando Vero lo confirma; la reutilización entra pendiente de aprobación.

## Implementado

1. Sección **Biblioteca de fotografías** con búsqueda por clave y descripción y filtros (con/sin fotografía, pendientes, aprobadas).
2. Miniaturas, nombre, clave, resolución, tamaño, procedencia y licencia por resultado.
3. Acciones: incorporar, aprobar, reemplazar, elegir principal (una sola por clave), ampliar, desasociar con confirmación.
4. **Recuperación automática** de la foto principal aprobada al seleccionar producto en la bandeja; no sobrescribe una foto manual sin confirmación.
5. **Guardar en biblioteca** desde resultados del buscador y desde la foto actual de la publicación (archivo, arrastrar, portapapeles, Wikimedia, futuros proveedores).
6. Original preservado antes de reducciones; detección de duplicados por SHA-256.
7. Cambio de descripción marca la asociación **Revisar**.
8. Indicadores: catálogo cargado, con foto aprobada, sin foto, porcentaje de cobertura (no presenta los 18 de PUBLICAR como catálogo completo de la empresa).
9. Separación de aprobación de fotografía y confirmación comercial de la publicación.
10. Seguridad: validación de origen/host existente, sin rutas del cliente (nombres internos generados por el servidor), validación de formato/dimensiones reutilizada (`seguridad.validar_imagen`), sin eliminación física de fotos con asociaciones vigentes.

## QA (QA_U02C.py, directorio temporal aislado)

15/15 PASS: regresión completa U01/U02/U02B (QA.py, 44 comprobaciones), guardar, reinicio de servidor y recuperación, recuperación sin internet (solo disco local), duplicado por hash, varias fotos por producto, cambio de principal, desasociar, asociaciones compartidas preservadas, claves con espacios y ceros, cambio de descripción, publicación con foto guardada, persistencia tras reinicio completo y datos operativos fuera de Git.

## Pendientes y riesgos

- **Windows sin probar** en este equipo (no se marca PASS).
- QA de regresión U02B depende de la red de Wikimedia: puede fallar intermitente por red; hay reintento.
- Eliminación física de fotos huérfanas y asociación multi-producto con confirmación explícita en UI quedan para unidad futura.

## U02C.1 · Extensión de Chrome para captura asistida (Linux)
### Implementado
- `extension-chrome/`: MV3 (manifest.json, background.js, popup.html/js/css, icons, README). Menú contextual «Enviar a Veriux» sobre imágenes; popup con estado de conexión, vista previa, resolución real, procedencia, producto de destino y acciones. Estado de sesión en `chrome.storage.session` (sobrevive a la suspensión del service worker). Sin frameworks, sin telemetría, sin código remoto.
- Permisos mínimos: `contextMenus`, `storage`, `alarms` + host solo `127.0.0.1`/`localhost`. Los bytes de la imagen los descarga el servicio local (`/api/imagen`, validación SSRF/tamaño/firma existente); la extensión no pide acceso a todos los sitios ni toca Google por su cuenta.
- Vinculación: token aleatorio por instalación (`servidor/ext.py`, guardado en `VERIUX_DATA_DIR/token_ext.txt`, nunca en el repositorio), endpoints `/api/ext/vincular`, `/api/ext/token-visible` (solo interfaz local), `/api/ext/revocar` (revocación). Se rechaza sin cabecera Origin local.
- Guardado: `/api/ext/guardar` reutiliza `biblioteca.incorporar`; toda fotografía entra **PENDIENTE** de aprobación (nunca se aprueba sola); duplicados por SHA-256 y reutilización idempotente; metadatos por cabeceras (clave, descripción, procedencia `extension`, URL de origen, sesión, operación).
- Sesión de lote: la extensión (service worker) guarda la sesión en `chrome.storage.session` (productos, índice, clave actual, consulta, pestaña administrada, contadores) y abre una sola pestaña con la búsqueda del producto actual; el popup muestra progreso y permite confirmar, repetir búsqueda, omitir, anterior, pausar/continuar y cancelar. La página de Veriux **no** transfiere la sesión a la extensión: el botón **«Buscar fotografías pendientes»** (`bs_ext`) abre en el navegador la búsqueda del primer producto sin foto aprobada y Vero confirma cada captura en el popup; la extensión avanza sola al siguiente producto al guardar.
- Veriux funciona exactamente igual sin la extensión instalada.
- Documentación: ADR-009, ROADMAP (U02C.1), README, GUIA_VERO, GUIA_EXTENSION_VERO (instalación, vinculación, primera búsqueda, actualizar, desvincular).

### QA (QA_U02C1.py, directorio temporal aislado)
27/27 PASS + regresiones completas U01/U02/U02B (QA.py) y U02C (QA_U02C.py): token y vinculación, rechazo sin autorización (guardar y bandeja), bandeja con claves/consultas/pendientes, guardado pendiente, reintento sin duplicado, reutilización por hash, recuperación de imagen, aprobación manual y reflejo en bandeja, rechazo de archivo falso, revocación (extensión vieja rechazada, código cambia), interfaz intacta sin extensión, sin secretos estáticos, manifest con permisos mínimos.
### Pruebas manuales pendientes (no automatizables aquí, NO marcadas PASS)
Menú contextual nativo en Chrome real; carga real de la extensión en chrome://extensions; Google Imágenes real (búsqueda, miniatura vs original, baja resolución, imagen inaccesible); sesión completa de 10 productos en navegador; cambio de pestaña y eliminación de producto durante búsqueda; recuperación tras suspensión del service worker; exportación PNG posterior; **Windows sin probar**.
### Pendientes y riesgos
- El popup usa `chrome.action.openPopup()` (Chrome 127+); en versiones anteriores Vero abre el ícono manualmente.
- La sesión de lote en la página de Veriux queda registrada vía `chromeSendMessage`; sin `externally_connectable`, el canal página→extensión se deja documentado: la guía indica vincular y usar el popup. El flujo principal (clic derecho → guardar → aprobar en Veriux) funciona sin ese canal.
- Puerto configurable: el popup guarda el puerto del servicio en `localStorage` (8765 por defecto) y permite cambiarlo con «Guardar puerto».
- Confirmación de fotografía: en sesión de lote, «Guardar en biblioteca» exige antes «Confirmar» para el producto actual.
- Origen controlado: el middleware acepta `chrome-extension://` solo para `/api/ext/*`, `/api/imagen` y `/api/estado`; el resto de Veriux responde 403 a ese origen.
- GIT: commit atómico local, sin datos operativos ni perfiles; sin push.

## U02C.1-R01A.2 · Consolidación (Linux)
### Qué se hizo
- **Trabajo previo conservado**: los ocho archivos modificados de R01A.1 (`QA_U02C1.py`, `buscador.js`, `extension-chrome/background.js`, `extension-chrome/manifest.json`, `extension-chrome/popup.html`, `extension-chrome/popup.js`, `servidor/app.py`, `servidor/ext.py`) se consolidan en un único commit atómico local. Sin cambios de producción en esta unidad.
- **Pruebas preservadas**: `QA_EXT_U02C1.py` (nuevo) incorpora las comprobaciones reutilizables de la batería de navegador (14 pruebas de la batería previa: las 3 que se resuelven por API —foto en biblioteca pendiente, no principal hasta aprobar y principal tras aprobar— quedan adaptadas y ampliadas; las 11 restantes necesitan Chrome real y siguen como prueba externa). Cubre además el origen `chrome-extension://` limitado a las rutas de la extensión, el código de vinculación solo para la interfaz local, la revocación y el puerto configurable del popup. Puerto configurable (`VERIUX_QA_PORT`, por defecto 8793), directorio temporal nuevo por ejecución, datos aislados por `VERIUX_DATA_DIR`, limpieza de lo que la propia prueba abre y sin tocar procesos ajenos.
- **Pruebas externas conservadas separadas**: las que necesitan Chrome real, el menú contextual nativo, un perfil o Google Imágenes no seadaptaron al repositorio porque requieren ID de extensión, perfil personal y contenido de Google; siguen siendo pruebas externas/manuales y quedan documentadas como tales (ADR-009, `GUIA_EXTENSION_VERO.md`).
- **Documentación al día**: `RUN_REPORT.md`, `ADR.md` (ADR-009), `GUIA_EXTENSION_VERO.md`, `README.md`, `ROADMAP.md` e `INICIO.md` describen la implementación real (puerto configurable, permisos mínimos, vinculación y revocación, confirmación de fotografía, guardado pendiente de aprobación, biblioteca permanente, funcionamiento actual de la sesión de lote y la limitación de comunicación página↔extensión).
### Validación
- `QA_EXT_U02C1.py`: 18/18 PASS (servicio aislado propio).
- `QA_U02C1.py`: 27/27 PASS (regresiones QA.py y QA_U02C.py incluidas).
- Batería de navegador: 14/14 PASS en la ejecución previa (R01A.1); no se repite porque esta unidad no cambia producción.
- Matriz de seguridad: 28/28 PASS en la ejecución previa (R01A.1); no se repite por lo mismo.
- `git diff --check`: sin errores de espacio en blanco.
### Git
- Commit atómico local: `fix(extension): stabilize Chrome integration, pairing and browser validation`.
- Etiqueta local: `v0.3.0-rc.1` (no se publica nada; sin push).
### Pendientes y riesgos
- **Pendientes declarados**: transferencia automática del lote desde Veriux, captura HTTPS completa mediante la extensión, menú contextual nativo, Google Imágenes con interacción humana, Chrome estable y **Windows sin probar**.
- La regresión de U02B depende de la red de Wikimedia: puede fallar intermitente por red.
- El popup usa `chrome.action.openPopup()` (Chrome 127+); en versiones anteriores Vero abre el ícono manualmente.
- Baja resolución se informa con umbral fijo de 640 px en el popup (lado Veriux usa el `UMBRAL_BAJA` del servidor al validar).
