# Guía de Vero · U02B buscador y U02C biblioteca de fotografías

## Qué resuelve

Antes tenías que buscar cada foto en Google, descargarla y cargarla a mano. Ahora cada publicación trae un botón **Buscar foto** y puedes elegir una imagen sin salir de la página.

## Cómo se usa

1. Agrega tus claves a la bandeja (hasta 10).
2. En cada publicación pulsa **Buscar foto**. Se abre el panel de búsqueda abajo.
3. Escribe lo que buscas: en español o en inglés. Ejemplos: `boligrafo negro`, `tijeras`, `folder`, `hoja opalina`.
4. Aparece una tira de miniaturas con el archivo de origen y su licencia.
5. Con **Usar esta foto** la imagen se aplica a esa publicación (igual que si la hubieras subido). Puedes cambiar de fotografía cuantas veces quieras.
6. Con **Buscar en todas** se buscan las 10 publicaciones de una sola vez y se ve el avance: *va 3 de 10*. **Cancelar** detiene la búsqueda.
7. Si no hay resultados, el panel te lo dice claro y te ofrece alternativas: buscar en otra fuente o pegar la imagen desde el portapapeles.

## Antes de empezar

El buscador usa un servicio local que se instala una vez:

- Windows: doble clic en `instalar.bat` y luego en `iniciar.bat`.
- Linux: `./instalar.sh` y después `./iniciar.sh`.
- La dirección queda en `INICIO.md`.

Si el servicio no está levantado, la página **igual funciona**: te avisa y puedes seguir con búsqueda manual o copiando la foto.

## Reglas que no se negocian

- Las fotos de archivo libre son **aproximadas**. Sirven para armar una publicación; la fotografía real del producto la confirmas tú.
- Cada imagen conserva su licencia de origen; el panel indica de dónde viene.
- Cambiar la fotografía **reinicia la confirmación** de la publicación: hay que volver a revisarla antes de exportar.
- No se suben fotos, costos ni datos del Excel a ningún servicio externo: la búsqueda solo envía el texto que escribiste.

## Si algo falla

- **"Sin resultados"**: prueba con palabras más generales (`tijeras` en vez de `tijeras de oficina`).
- **Aviso de servicio caído**: el botón `iniciar` de tu sistema lo levanta; después recarga la página.
- **Carga desde el portapapeles**: funciona con el portapapeles de Windows y con el de Linux (Ctrl+V).

## Biblioteca de fotografías (U02C)

La biblioteca guarda las fotos que ya confirmaste en **tu propio equipo**, para no volver a buscarlas nunca más. Al final de la página está la sección **Biblioteca de fotografías**.

### Cómo guardar una foto

- En el buscador, cada resultado tiene el botón **Guardar en biblioteca**.
- También puedes armar una publicación con la foto (archivo, arrastrar, portapapeles) y pulsar **Guardar en biblioteca la foto actual**.

### Cómo funciona

1. La foto se guarda con la clave del producto y queda **pendiente de aprobación**.
2. En la sección Biblioteca búscala por clave o descripción y pulsa **Aprobar** cuando confirmes que es la foto correcta del producto.
3. Con **Principal** eliges cuál es la foto oficial del producto (una sola por clave).
4. A partir de ahí, cada vez que elijas ese producto en la bandeja, **la foto principal aprobada se recupera sola**. Si ya habías puesto otra foto a mano, te pregunta antes de reemplazarla.
5. **Desasociar** quita la foto del producto sin borrarla del equipo; si la misma foto sirve para otro producto, se comparte cuando tú lo confirmes.

### Datos útiles

- Todo vive en tu equipo y funciona **sin internet**.
- Los contadores de arriba dicen cuántas fotos aprobadas llevas del catálogo que cargaste en la sesión, y su porcentaje de cobertura.
- Si cambia la descripción de un producto, su asociación se marca **Revisar** para que la vuelvas a confirmar.
- Las fotos guardadas no se pierden al actualizar la aplicación.

## Extensión de Chrome (U02C.1)
Para buscar fotos directamente en Google y mandarlas a Veriux con clic derecho: sigue `GUIA_EXTENSION_VERO.md`. Las fotos llegan pendientes y las apruebas en la sección Biblioteca de fotografías.
