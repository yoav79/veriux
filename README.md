# Reyes Studio · piloto de preparación de publicaciones

Preparador de estados de publicación para papelerías: hasta 10 claves por sesión, con datos editables, fotografía, confirmación y descarga en PNG de 1080 × 1920.

## Cómo se usa

1. `instalar.bat` (Windows) o `./instalar.sh` (Linux) — una sola vez.
2. `iniciar.bat` (Windows) o `./iniciar.sh` (Linux) — levanta el servicio local y abre `http://127.0.0.1:8765/`.

Sin el servicio, `ABRIR.html` también funciona (doble clic): la bandeja, la confirmación y la descarga siguen disponibles; solo se apaga el buscador automático de fotografías.

## Qué hay

- **Bandeja de 10 publicaciones** con estados LISTA / INCOMPLETA / BORRADOR, sin claves duplicadas.
- **Buscador de fotografías** (U02B): busca en archivos libres con licencia, trae alternativas de búsqueda manual y permite cargar desde el portapapeles.
- **Biblioteca de fotografías** (U02C): guarda en el equipo (SQLite + archivos en `~/.local/share/veriux/`, en Windows `%LOCALAPPDATA%/Veriux/`) las fotos aprobadas con su clave, permite aprobar, elegir la principal y reutilizarlas sin internet. La foto principal aprobada se recupera sola al elegir el producto en la bandeja.
- **Exportación PNG 1080 × 1920** con logo, nombre y precio.
- **Servicio local** en `servidor/` (FastAPI): búsqueda de imágenes con validación de destino, tamaño y firma; imágenes servidas desde el mismo origen para no manchar el lienzo.

## Catálogo

`productos.js` se genera con `actualizar.py` a partir del reporte de Excel (`xlrd 2.x`). No se sube el Excel a ningún servicio: el catálogo viaja en el archivo JS.

## Pruebas

```bash
./instalar.sh                       # dependencias del servicio
pip install playwright && playwright install chromium
python QA.py
python QA_U02C.py
python QA_U02C1.py
python QA_EXT_U02C1.py
```

`QA.py` corre 44 comprobaciones en 5 secciones: regresión U01/U02 en modo archivo, la misma regresión servida por el servicio, U02B (búsqueda, selección, reemplazo, reinicio de aprobación, lote de 10, cancelación, sin resultados, portapapeles, exportación, consola limpia), guiones de instalación/arranque y medición de eficacia con productos reales del catálogo. Usa datos ficticios y el logo como imagen de prueba.

`QA_U02C.py` cubre los 15 puntos de la biblioteca (guardar, persistencia tras reinicio, recuperación sin internet, duplicados, múltiples fotos por producto, principal, desasociar, asociaciones compartidas, claves con espacios y ceros, cambio de descripción, publicación con foto guardada y datos fuera de Git) en un directorio temporal aislado.

`QA_U02C1.py` (27 comprobaciones) cubre el contrato de la extensión de Chrome por API: token de vinculación, rechazo sin autorización, bandeja de sesión, guardado pendiente de aprobación, reutilización por hash, revocación, manifiesto con permisos mínimos y ausencia de secretos estáticos.

`QA_EXT_U02C1.py` (18 comprobaciones) cubre por API las partes reutilizables de la batería de navegador: origen `chrome-extension://` limitado a las rutas de la extensión, código de vinculación solo para la interfaz local, guardado pendiente con procedencia `extension`, no principal hasta aprobar, principal y con foto tras aprobar, revocación y puerto configurable. Corre sin Chrome, sin perfil personal y sin contenido de Google: directorio temporal nuevo por ejecución, datos aislados por `VERIUX_DATA_DIR`, puerto configurable con `VERIUX_QA_PORT` y limpieza de lo que la propia prueba abre.

## Repositorio

`https://github.com/yoav79/veriux` · rama `main`.

## Documentos

`AGENTS.md` (reglas), `ADR.md` (decisiones), `ROADMAP.md`, `RUN_REPORT.md` (evidencia), `GUIA_VERO.md` (guía de uso). La especificación del exportador del ERP y su plantilla están en `docs/erp/`.

## Extensión de Chrome (U02C.1)
Carpeta `extension-chrome/`: captura asistida desde Google Imágenes con clic derecho → «Enviar a Veriux». Instalación local descomprimida, guía en `GUIA_EXTENSION_VERO.md`. Las fotografías entran pendientes de aprobación a la biblioteca; sin la extensión Veriux funciona igual que antes. Permisos mínimos (`contextMenus`, `storage`, `alarms` + `127.0.0.1`/`localhost`), puerto del servicio configurable en el popup y confirmación explícita de la fotografía antes de guardarla en una sesión de lote. Pendientes: transferencia automática del lote desde Veriux, captura HTTPS completa dentro del navegador, menú contextual nativo, Google Imágenes con interacción humana, Chrome estable y Windows.
