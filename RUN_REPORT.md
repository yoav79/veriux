# RUN_REPORT · U02

- **Unidad:** U02 — Bandeja de preparación de publicaciones.
- **Estado:** PASS en Linux (Chromium/Playwright, 16 pruebas). **Windows y Edge sin probar: pendiente.** No se marca PASS en Windows.

## Implementado

1. Bandeja de hasta **10 publicaciones distintas** por sesión, cada una independiente (clave, nombre original, nombre comercial editable, precio, unidad y presentación, fotografía, confirmación, estado y orden).
2. Estados **LISTA / INCOMPLETA / BORRADOR** con aviso explícito de lo que falta ("Falta: precio, fotografía…").
3. Acciones por publicación: **agregar, editar, eliminar con confirmación, subir, bajar, ver/editar y descargar individualmente**. Solo se descarga lo que está **LISTA**.
4. Se **impiden claves duplicadas** y la undécima publicación (aviso visible en el editor).
5. Encabezado con indicadores: **preparadas, listas, pendientes y espacios disponibles**.
6. **Miniaturas reales** de cada diseño (se generan con la misma función que la vista previa y la descarga) y vista previa en **1080 × 1920**.
7. La **confirmación se reinicia** al cambiar nombre, precio, unidad o fotografía.
8. **Aviso al abandonar la página** (`beforeunload`) cuando hay publicaciones sin guardar de forma permanente.
9. Estado y datos separados del renderizado; una sola función de dibujo; fotografías reducidas a 1600 px y liberadas al borrar o descartar.

## Archivos

- `ABRIR.html` — reescrito: bandeja, editor, vista previa, indicadores, miniaturas, `beforeunload` y logo incrustado (data-URI) sin cambios.
- `QA.py` — reescrito: 16 pruebas (regresión U01 + los 14 QA obligatorios de U02 + revisión de interfaz).
- `README.md`, `GUIA_VERO.md`, `ADR.md` (ADR-006), `ROADMAP.md`, `RUN_REPORT.md` — documentación actualizada.
- `productos.js`, `actualizar.py`, `logo.webp` — **sin cambios** (catálogo original intacto).

## Pruebas ejecutadas

`python QA.py` con Chromium (Playwright, Linux), datos ficticios:

| # | Prueba | Resultado |
|---|---|---|
| 01 | Regresión U01 (18 productos: limpieza de precio/aprobación al cambiar de clave y PNG 1080×1920) | PASS |
| 02 | Agregar 10 productos distintos (preparadas 10, espacios 0) | PASS |
| 03 | Impedir claves duplicadas | PASS |
| 04 | Impedir agregar el producto número 11 | PASS |
| 05 | Editar una publicación sin afectar las demás | PASS |
| 06 | Eliminar una publicación con confirmación | PASS |
| 07 | Subir y bajar de posición | PASS |
| 08 | Validar publicaciones incompletas | PASS |
| 09 | La confirmación se invalida al cambiar un dato | PASS |
| 10 | Descargar individualmente una publicación lista | PASS |
| 11 | Vista previa 1080 × 1920 | PASS |
| 12 | Las fotografías no se mezclan entre publicaciones (miniaturas y vista previa, rojo vs azul) | PASS |
| 13 | Funcionamiento sin conexión (red cortada, cero peticiones http) | PASS |
| 14 | Un borrador puede completarse después | PASS |
| 15 | Aviso antes de abandonar la página con publicaciones sin guardar | PASS |
| 16 | Interfaz legible, sin desbordes ni errores de consola | PASS |

Guardrails: sintaxis JS validada (`node --check`), sin recursos externos, logo incrustado verificado, sin residuos de depuración, consola del navegador sin errores.

## Limitaciones conocidas

- Sin persistencia: al cerrar la página se pierde todo (fuera de alcance en U02).
- La confirmación "dejar la página" depende del navegador; el aviso se muestra cuando el navegador lo permite.
- Las fotografías se reducen a 1600 px (el PNG final se dibuja a 1080 × 1920); no se reescala el original.
- Sin ZIP, calendario, base de datos, búsqueda de fotos ni integraciones (fuera de alcance).

## Pendientes

- Repetir `QA.py` en **Windows** con Edge y Chrome antes de dar PASS a U01 y U02 en ese sistema.
- Validación visual de Vero con fotos reales autorizadas.

## Riesgos

- El logo vive incrustado como data-URI en `ABRIR.html`: si cambia el logo hay que regenerarlo.
- `productos.js` sigue siendo la fuente del catálogo; cualquier recarga del Excel debe seguir usándolo sin modificarlo a mano.
