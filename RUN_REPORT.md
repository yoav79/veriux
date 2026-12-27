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
- Sesión de lote: `/api/ext/bandeja` recibe los productos de la bandeja (clave, descripción, consulta preparada) y marca los que ya tienen foto aprobada; el botón **«Buscar fotografías pendientes»** (`bs_ext`) en Veriux arma y envía la sesión. La sesión guarda sesión/operación/clave/pestaña; controles de pausa, continuar, omitir, anterior, repetir búsqueda, cancelar y confirmación explícita antes de guardar.
- Veriux funciona exactamente igual sin la extensión instalada.
- Documentación: ADR-009, ROADMAP (U02C.1), README, GUIA_VERO, GUIA_EXTENSION_VERO (instalación, vinculación, primera búsqueda, actualizar, desvincular).

### QA (QA_U02C1.py, directorio temporal aislado)
27/27 PASS + regresiones completas U01/U02/U02B (QA.py) y U02C (QA_U02C.py): token y vinculación, rechazo sin autorización (guardar y bandeja), bandeja con claves/consultas/pendientes, guardado pendiente, reintento sin duplicado, reutilización por hash, recuperación de imagen, aprobación manual y reflejo en bandeja, rechazo de archivo falso, revocación (extensión vieja rechazada, código cambia), interfaz intacta sin extensión, sin secretos estáticos, manifest con permisos mínimos.
### Pruebas manuales pendientes (no automatizables aquí, NO marcadas PASS)
Menú contextual nativo en Chrome real; carga real de la extensión en chrome://extensions; Google Imágenes real (búsqueda, miniatura vs original, baja resolución, imagen inaccesible); sesión completa de 10 productos en navegador; cambio de pestaña y eliminación de producto durante búsqueda; recuperación tras suspensión del service worker; exportación PNG posterior; **Windows sin probar**.
### Pendientes y riesgos
- El popup usa `chrome.action.openPopup()` (Chrome 127+); en versiones anteriores Vero abre el ícono manualmente.
- La sesión de lote en la página de Veriux queda registrada vía `chromeSendMessage`; sin `externally_connectable`, el canal página→extensión se deja documentado: la guía indica vincular y usar el popup. El flujo principal (clic derecho → guardar → aprobar en Veriux) funciona sin ese canal.
- Baja resolución se informa con umbral fijo de 640 px en el popup (lado Veriux usa el `UMBRAL_BAJA` del servidor al validar).
- GIT: commit atómico local, sin datos operativos ni perfiles; sin push.
