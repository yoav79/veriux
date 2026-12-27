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

## U02C.1-R01B.1 · Sesión persistente de búsqueda (backend, Linux)
### Qué resuelve
Veriux y la extensión de Chrome comparten una **sesión de búsqueda persistente**: el servicio local (FastAPI) es la autoridad del estado del lote y SQLite conserva el progreso, de modo que el trabajo sobrevive a un reinicio. La extensión pasa a ser cliente del servicio (no depende de la página). Unidad **solo backend**: no se tocó `ABRIR.html`, `buscador.js` ni `extension-chrome/`.

### Modelo de datos (SQLite, misma base que la biblioteca)
- `lotes`: id, estado (`READY`/`ACTIVE`/`PAUSED`/`COMPLETED`/`CANCELLED`), creado, actualizado, terminado.
- `lote_productos`: id, lote_id, clave, descripcion, consulta, posicion, estado (`PENDING`/`SEARCHING`/`CAPTURED`/`REUSED`/`SKIPPED`), foto_id, actualizado.
- `lote_operaciones`: operacion, lote_id, producto_id, clave, foto_id, contenido, creado (idempotencia de capturas).
- Inicialización idempotente; **no borra** la biblioteca existente. Sin precios ni costos en el lote.

### Contratos API (documentación para R01B.2)
Dos familias separadas. Las rutas `/api/lote/*` son de la **interfaz local** (las valida el middleware de Host y Origen ya existente; el origen `chrome-extension://` recibe 403). Las rutas `/api/ext/lote/*` son de la **extensión** y exigen `x-veriux-token` (sin token o con token erróneo → 403; el token se revoca con `POST /api/ext/revocar`).

Responses: `200` con el objeto indicado, `400` regla violada, `403` sin autorización, `404` lote o producto inexistente, `409` conflicto (lote ya finalizado, lote ya iniciado, otro lote vigente, operación repetida incompatible, producto ya cerrado). El error va como `{"error": "..."}`.

#### Interfaz local
| Operación | Petición | Respuesta |
|---|---|---|
| Crear lote | `POST /api/lote/crear` `{"productos":[{"clave":"AC 010","descripcion":"PASTA","consulta":"pasta"}]}` | `{"lote_id":"…","estado":"READY","creado":"…","actualizado":"…","terminado":null,"productos":[…],"resumen":{…}}` |
| Lote vigente | `GET /api/lote/vigente` | `{"lote": {…} \| null}` |
| Lote por id | `GET /api/lote/{lote_id}` | lote completo (productos en orden + resumen) |
| Resumen | `GET /api/lote/{lote_id}/resumen` | `{"lote_id","estado","total","pendientes","en_busqueda","capturados","reutilizados","omitidos","cerrados","producto_actual","porcentaje_avance","creado","actualizado","terminado"}` |
| Iniciar / Pausar / Continuar / Cancelar | `POST /api/lote/{lote_id}/iniciar` (idem `pausar`, `continuar`, `cancelar`) | lote completo con el `estado` nuevo |
| Omitir | `POST /api/lote/{lote_id}/omitir` `{"clave":"AC 010"}` | lote completo |
| Cambiar consulta | `POST /api/lote/{lote_id}/consulta` `{"clave":"AC 010","consulta":"pasta barrilito"}` | producto actualizado |

Producto devuelto: `{"producto_id","lote_id","clave","descripcion","consulta","posicion","estado","foto_id","actualizado"}`.

#### Extensión (cabecera `x-veriux-token`)
| Operación | Petición | Respuesta |
|---|---|---|
| Lote vigente | `GET /api/ext/lote/vigente` | `{"lote": {…} \| null}` |
| Lote por id | `GET /api/ext/lote/{lote_id}` | lote completo |
| Resumen | `GET /api/ext/lote/{lote_id}/resumen` | resumen (mismo objeto que arriba) |
| Siguiente producto | `POST /api/ext/lote/{lote_id}/siguiente` | `{"lote_id","producto":{…}\|null,"completado":false,"resumen":{…}}` |
| Capturar | `POST /api/ext/lote/{lote_id}/captura` (cuerpo binario) | `{"ok":true,"repetido":false,"lote_id","producto":{…},"foto_id":"…","resumen":{…}}` |
| Omitir | `POST /api/ext/lote/{lote_id}/omitir` `{"clave":"AC 010"}` | lote completo |
| Iniciar / Pausar / Continuar / Cancelar | `POST /api/ext/lote/{lote_id}/iniciar` (idem) | lote completo |

Cabeceras de `captura`: `x-veriux-token`, `x-veriux-clave` (obligatoria), `x-veriux-operacion` (identificador de operación, obligatorio), `x-veriux-nombre`, `x-veriux-descripcion`, `x-veriux-url` (opcionales) y, en vez de cuerpo binario, `x-veriux-foto-id` para reutilizar una fotografía ya guardada (debe estar asociada a esa clave; si no, 400). Enviar imagen y `x-veriux-foto-id` a la vez → 400.

Ejemplo de captura:
```http
POST /api/ext/lote/8f3c1a2b4d5e6f70/captura
x-veriux-token: <token vigente>
x-veriux-clave: AC 010
x-veriux-operacion: 3f9a-uuid-de-la-operacion
x-veriux-nombre: captura.png
Content-Type: image/png

<bytes PNG>
```

### Reglas y transiciones
- Un solo lote **no finalizado** por instalación (crear otro → 409). Los lotes finalizados se conservan.
- Máximo 10 productos; claves duplicadas → 400; orden original de la bandeja conservado; espacios internos y ceros de las claves intactos.
- Productos con fotografía principal **aprobada** → `REUSED` (no se vuelven a buscar). Si todos la tienen, el lote nace `COMPLETED`.
- `CAPTURED` significa «fotografía capturada», **no aprobada**: entra en la biblioteca pendiente de aprobación comercial.
- La captura es **idempotente** por `x-veriux-operacion`: repetirla con el mismo contenido no duplica efectos (`repetido: true`, mismo `foto_id`); repetirla con contenido incompatible → 409. Si el guardado de la fotografía falla, el producto **no** se marca `CAPTURED`.
- Nunca hay dos productos `SEARCHING` en el mismo lote: `siguiente` devuelve el producto ya en búsqueda (un doble clic no avanza dos posiciones).
- Operaciones sobre lotes `COMPLETED`/`CANCELLED` → 409. El resumen calcula total, pendientes, en búsqueda, capturados, reutilizados, omitidos, producto actual y porcentaje de avance.

### Validación (Linux; **Windows sin probar**, no se marca PASS)
- `QA_LOTE.py` (nuevo, almacenamiento temporal aislado, SQLite y servicio reales): **32/32 PASS** — creación de 10 productos, rechazo del 11.º, claves duplicadas, segundo lote vigente, recuperación tras reiniciar del servicio, reutilización de fotos aprobadas, omisión, captura válida, captura repetida sin duplicar, contenido incompatible, foto de otra clave, pausa/continuación, cancelación, finalización, lote totalmente reutilizado, rechazo sin autorización, origen no permitido, conservación de la biblioteca y resumen con orden de productos.
- Regresiones: `QA.py` 44/44 PASS, `QA_U02C.py` 17/17 PASS, `QA_U02C1.py` 27/27 PASS (esta última ya incluye las dos anteriores).
- `python -m py_compile` de los archivos tocados: OK. `git diff --check`: sin errores de espacio en blanco.

### Pendientes y riesgos
- **R01B.2** (no iniciada): cliente de la extensión y verificación en navegador real.
- La interfaz de Veriux (`ABRIR.html`, `buscador.js`) sigue sin usar la API del lote: hasta R01B.2 el lote se crea por API.
- La regresión de U02B/U02C depende de la red de Wikimedia: puede fallar intermitente por red.
- **Windows sin probar** en este equipo (no se marca PASS).

## U02C.1-R01B.2A · Interfaz web de la sesión de búsqueda (Linux)

### Qué resuelve
Veriux (la página) muestra la **sesión de búsqueda persistente** que el servicio local ya guardaba: el panel de búsqueda pendiente no se pierde al cerrar la página ni al reiniciar el equipo, y el avance se ve en vivo sin depender de la extensión de Chrome. Unidad **solo interfaz**: el backend de la sesión (`servidor/lote.py`) no se tocó; solo se añadió la ruta que sirve `lote.js`.

### Implementado
1. `lote.js` (nuevo, cliente del servicio): crea el lote desde la bandeja, recupera el lote vigente al abrir Veriux y lo vuelve a recuperar al recargar la página; iniciar, pausar, continuar, cancelar (con confirmación), omitir publicación y cambiar la consulta de un producto.
2. Panel en `ABRIR.html`: estado de la búsqueda, contadores (publicaciones, recuperadas, pendientes, recibidas, omitidas), publicación actual, barra de avance y una fila por publicación con su estado (`Pendiente`, `En búsqueda`, `Fotografía recibida`, `Fotografía recuperada`, `Omitida`).
3. El botón **Buscar fotografías pendientes** abre el panel (sustituye la apertura directa de Google Imágenes).
4. **Bandeja distinta del lote vigente**: aviso con tres opciones (continuar la búsqueda anterior, cancelarla y empezar con la bandeja, volver a la bandeja). La bandeja sigue en memoria: solo el avance del lote se guarda.
5. Fotografía principal aprobada: si la publicación no tiene foto, se recupera sola de la biblioteca; si tiene una foto puesta a mano, **se pregunta antes** de reemplazarla. Una foto pendiente de aprobación nunca se aplica sola.
6. Revisión de fotos pendientes: el botón **Revisar fotos pendientes de aprobación** abre la biblioteca filtrada por *pendientes* de esa clave.
7. Actualización en vivo: consulta del lote cada 3 s mientras la búsqueda está en curso; se suspende con la pestaña oculta. Si el servicio no responde, se conserva el último estado conocido y avisa; al volver la conexión el panel se reanuda solo.

### Decisiones
- El servicio local sigue siendo la autoridad del estado; la interfaz no guarda el lote en el navegador. Sin SSE ni WebSocket: consulta periódica.
- El lote no guarda precios ni costos (ya estaba así en el backend) y la interfaz tampoco los envía.

### Archivos
- Nuevos: `lote.js` (cliente del panel de búsqueda), `QA_LOTE_UI.py` (21 comprobaciones en navegador real).
- Modificados: `ABRIR.html` (panel y carga de `lote.js`), `buscador.css` (estilos del panel), `buscador.js` (el botón `bs_ext` abre el panel), `servidor/app.py` (ruta `GET /lote.js`), `ADR.md`, `ROADMAP.md`, `GUIA_VERO.md`, `RUN_REPORT.md`.

### QA
- `QA_LOTE_UI.py` (nuevo): Chromium real + servicio real con directorio de datos temporal. **21/21 PASS**. Cubre bandeja vacía, creación, no duplicación, recuperación al abrir y al recargar, iniciar/pausar/continuar, foto capturada por los endpoints reales de la extensión con credencial temporal de QA, progreso en vivo, bandeja distinta, cancelar con confirmación, lote de 10, productos reutilizados, foto manual no pisada, pérdida y recuperación de conexión, lote totalmente reutilizado, regresión de bandeja y descarga individual, y consola sin errores.
- Regresión: `QA.py` (todo PASS), `QA_U02C1.py` (27/27), `QA_U02C.py` (todo PASS), `QA_LOTE.py` (32/32), `QA_EXT_U02C1.py` (todo PASS).
- `node --check` de `lote.js` y `buscador.js`: OK. `py_compile` de los archivos Python tocados: OK. `git diff --check`: sin errores de espacio en blanco.

### Pendientes y riesgos
- **Windows sin probar: pendiente.** No se marca PASS en Windows.
- La integración con la extensión de Chrome (transferir el lote a la extensión, capturarla y devolverla) es la unidad siguiente: hoy la captura llega por los endpoints `/api/ext/lote/*` y la interfaz solo la refleja.
- El botón **Buscar fotografías pendientes** ya no abre Google Imágenes: esa forma de buscar sigue disponible con **Buscar en todas** del buscador por lote.
- La búsqueda por lote del buscador (U02B) y la sesión persistente son dos caminos distintos; unificarlos es decisión de arquitectura, no de esta unidad.

## U02C.1-R01B.2B · Extensión conectada a la sesión persistente (Linux)

### Qué resuelve
La extensión de Chrome deja de ser dueña de su propio estado: **es cliente del lote que ya vive en SQLite**. Al abrirla recupera el lote vigente, abre Google Imágenes del producto que toca, guarda la fotografía elegida con clic derecho (confirmación humana) y **avanza sola** al siguiente producto; Veriux refleja el progreso y las fotos recibidas.

### Implementado
1. `extension-chrome/popup.js`: el popup consulta `/api/ext/lote/vigente` y pinta el lote (progreso, producto actual, contadores); botones **Abrir Google Imágenes** (o **Comenzar búsqueda** si el lote está `READY`), **Confirmar fotografía**, **Guardar fotografía**, **Repetir búsqueda**, **Omitir producto**, **Pausar/Continuar/Cancelar**. Tras guardar, pide el siguiente producto y abre su búsqueda.
2. `extension-chrome/background.js`: reducido al menú contextual (guarda la imagen seleccionada con un `opId` para que la captura sea idempotente). **Sin copia del estado del lote**: no quedan índice, contadores ni lista de productos en el navegador.
3. `servidor/app.py`: una ruta nueva, `POST /api/ext/lote/{id}/consulta` (token), para que «Repetir búsqueda» cambie la consulta **en el servidor** y no en la extensión.
4. Captura individual conservada: sin lote vigente, el popup deja escribir la clave de destino (con sugerencias del lote) y guarda en la biblioteca (`/api/ext/guardar`).

### Contratos y reglas que se mantienen
- Autenticación: todo `/api/ext/*` exige `x-veriux-token`; sin él → 403. Las rutas `/api/lote/*` siguen siendo solo de la interfaz local.
- Seguridad: sin permisos nuevos en el manifiesto; los bytes siguen validándose en el servicio (destino, tamaño, firma real).
- Aprobación humana: `CAPTURED` no es fotografía aprobada; entra en la biblioteca **pendiente** de aprobación de Vero.
- Idempotencia: repetir la misma captura no duplica nada; con contenido incompatible → 409.
- Recuperación: el popup lee el estado del servidor al abrirse (el service worker puede morir); la pestaña de búsqueda se reutiliza o se vuelve a abrir.

### Archivos
- Nuevos: `QA_EXT_LOTE.py` (24 comprobaciones por API), `QA_EXT_LOTE_UI.py` (10 comprobaciones en navegador real).
- Modificados: `extension-chrome/popup.js`, `extension-chrome/popup.html`, `extension-chrome/background.js`, `servidor/app.py`, `ROADMAP.md`, `RUN_REPORT.md`.

### QA (Linux; **Windows sin probar**, no se marca PASS)
- `QA_EXT_LOTE.py`: **24/24 PASS** — token, recuperación del lote vigente, separación de familias de rutas, siguiente producto (sin doble avance), captura idempotente, foto de otra clave rechazada, cambio de consulta, omisión, cierre del lote y ausencia de estado duplicado en la extensión.
- `QA_EXT_LOTE_UI.py`: **10/10 PASS** — popup real + servicio real (Chromium): recupera el lote, muestra la foto elegida, exige confirmación humana, abre Google Imágenes del producto actual, marca `CAPTURED`, deja la foto pendiente de aprobación, **avanza solo** al siguiente producto, Veriux muestra el progreso y la foto recibida, captura individual y consola sin errores.
- Regresión relacionada: `QA_EXT_U02C1.py` 18/18 PASS, `QA_LOTE.py` 32/32 PASS.
- `node --check` de los JS de la extensión: OK. `py_compile` de los Python tocados: OK. `git diff --check`: sin errores de espacio en blanco.
- `QA_U02C1.py` / `QA.py` **no se pudieron completar**: la regresión de U02B/U02C depende de la red externa (Wikimedia/Google) y se queda colgada; se comprobó que en el commit base `3da44be` pasa lo mismo (bloqueo del entorno, no de esta unidad).

### Pendientes y riesgos
- **Windows sin probar: pendiente.** No se marca PASS en Windows.
- Prueba externa/manual: Chrome con la extensión cargada, menú contextual nativo, clic derecho en Google Imágenes real (Google bloquea la automatización) y confirmación en el popup.
- El botón **Anterior** del popup se retiró: no existe contrato de servidor para retroceder y mantenerlo exigiría duplicar el estado del lote en la extensión.
