# Guía de la extensión · para Vero

## Qué hace
Te deja buscar fotos en Google Imágenes y mandarlas a Veriux con **clic
derecho → «Enviar a Veriux»**, sin descargar archivos a mano. Las fotos
quedan en tu biblioteca, **pendientes de tu aprobación** en Veriux.

## 1. Iniciar Veriux
- Windows: doble clic en `iniciar.bat`.
- Linux: `./iniciar.sh`.
- Se abre la página de Veriux. Si no, entra a la dirección que aparece
  (normalmente `http://127.0.0.1:8765/`).

## 2. Cargar la extensión (una sola vez)
1. Abre Chrome y escribe `chrome://extensions/` en la barra.
2. Activa **Modo de desarrollador** (arriba a la derecha).
3. Pulsa **Cargar extensión sin empaquetar**.
4. Selecciona la carpeta **`extension-chrome`** de este proyecto.

## 3. Vincular con Veriux
1. En la página de Veriux, en el panel **Biblioteca**, pulsa
   **«Vincular extensión»** y **copia el código** que aparece.
2. Pulsa el ícono de la extensión Veriux en Chrome.
3. Pega el código y pulsa **Vincular**. Verás «Veriux está conectado».

## 3 bis. Si Veriux no está en el puerto 8765
El popup tiene un campo **«Puerto del servicio»** (por defecto 8765). Si
Veriux corre en otro puerto (por ejemplo 8766), escribe ese número y pulsa
**«Guardar puerto»**. La extensión lo recuerda para las próximas veces.

## 4. Primera búsqueda
1. Agrega tus claves a la bandeja de Veriux (hasta 10).
2. Pulsa **«Buscar fotografías pendientes»** (panel del buscador). Se abre en
   Chrome Google Imágenes con la búsqueda del primer producto que todavía no
   tiene foto aprobada.
3. **Clic derecho sobre una imagen → «Enviar a Veriux»**.
4. En el popup revisa la vista previa, la resolución real y el producto de
   destino, pulsa **«Confirmar»** (la foto queda asignada a ese producto) y
   después **«Guardar en biblioteca»**.
5. Veriux guarda la foto y la sesión avanza al siguiente producto: la
   extensión actualiza sola la pestaña de Google Imágenes con la búsqueda
   siguiente. Repite hasta terminar; el popup muestra el resumen:
   procesados, incorporadas, reutilizadas, omitidas, pendientes y errores.
6. Regresa a Veriux y aprueba las fotografías en la biblioteca.

Si la búsqueda no avanza, el popup tiene **«Repetir búsqueda»**, **«Omitir»**,
**«Anterior»**, **«Pausar»/«Continuar»** y **«Cancelar»**.

## 5. Aprobar en Veriux
Las fotos llegan **pendientes**. Entra a la sección **Biblioteca de
fotografías**, revísalas y apruébala para que sean la principal de cada
producto. Hasta que las apruebes, Veriux no las usa como principal.

## 6. Actualizar la extensión
Si te entrego una versión nueva: en `chrome://extensions/` pulsa el botón
**circular de recargar** sobre la tarjeta de Veriux. Los datos guardados no
se pierden.

## 7. Desvincular
- Desde la extensión: pulsa **Desvincular** en el popup.
- Desde Veriux: pulsa **Revocar código**; la extensión deja de funcionar
  hasta que vincules de nuevo con el código nuevo.

## Si algo falla
- **«Abre Veriux para continuar»**: el servicio no está levantado; corre
  `iniciar.bat` / `iniciar.sh` y recarga el popup. Si está levantado en otro
  puerto, ajústalo en el popup («Guardar puerto»).
- **Imagen que no se puede obtener**: usa las alternativas — copiar y pegar
  en Veriux (Ctrl+V), subirla desde el disco, o abrir la página original.
- **«Esta fotografía tiene baja resolución»**: busca una más grande o
  acepta el aviso si la vas a usar en tamaño pequeño.
- **«Guardar en biblioteca» no hace nada**: en sesión de lote falta
  confirmar antes la fotografía para el producto actual.

## Lo que no hace (a propósito)
- No aprueba fotos sola: tú decides.
- No envía costos, precios ni datos del Excel a Google.
- No funciona sin Veriux iniciado en la misma computadora.
- No transfiere sola el lote desde Veriux a la extensión: la página de
  Veriux abre la búsqueda del primer producto pendiente y tú confirmas cada
  foto en el popup.

## Pendiente de implementación (aún no existe)
- Transferencia automática del lote desde Veriux a la extensión.
- Captura completa de la imagen dentro del navegador (HTTPS directo).
- Menú contextual nativo en Chrome estable.
- Google Imágenes con interacción humana (selección asistida).
- Pruebas en Chrome estable y en Windows.
