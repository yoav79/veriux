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
