# Extensión Veriux · captura asistida de fotografías

Extensión local de Chrome (Manifest V3) para llevar fotografías de Google
Imágenes a la biblioteca de Veriux sin descargar archivos a mano.

## Permisos solicitados (solo los imprescindibles)

- `contextMenus`: el menú «Enviar a Veriux» sobre imágenes.
- `storage`: guardar el código de vinculación y el estado de la sesión
  (sobrevive a la suspensión del service worker).
- `alarms`: reservado para reintento de conexión.
- Host: únicamente `http://127.0.0.1/*` y `http://localhost/*`.
  **No** pide acceso a todos los sitios ni a Google: los bytes de la imagen
  los descarga el servicio local de Veriux (`/api/imagen`), que ya valida
  destino público, tamaño y contenido real.

## Privacidad

Sin telemetría, sin servicios externos, sin lectura de historial ni cookies.
La consulta enviada a Google es solo la descripción comercial del producto
(nunca costos, precios ni datos del Excel).

## Flujo

1. Clic derecho sobre una imagen → **Enviar a Veriux**.
2. El popup muestra vista previa, resolución real, procedencia y producto
   de destino (de la sesión de lote o elegido de la bandeja).
3. **Guardar en biblioteca**: la fotografía entra **pendiente de
   aprobación**; Vero la aprueba desde Veriux. Nunca se aprueba sola.
