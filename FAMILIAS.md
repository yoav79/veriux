# Familias en Veriux

En Productos busca por nombre o clave. Pulsa **Elegir todos juntos** o marca los colores que quieras y elige **Juntos** o **Por separado**. Escribe el precio común o usa **Cambiar por color**. Verifica la presentación y pulsa **Continuar**. Los precios de la tanda no se guardan en el catálogo.

### Opciones avanzadas

Abre **Opciones avanzadas** para gestionar familias personalizadas.

En Productos, usa **Ver familia** junto a una clave, o abre **Familias** y expande una sugerencia o una selección guardada. También puedes marcar dos o más productos individuales y aceptar una propuesta de agrupación. Si no aparece una coincidencia, usa **Crear familia con mi selección** o **Nueva familia** y busca claves.

- Comprueba que las presentaciones sean compatibles. Marca colores, corrige etiquetas y usa Subgrupo para separar puntas, tamaños u otras variantes. Si la descripción de una clave guardada cambió, hay que revisarla y volver a marcarla.
- Indica la unidad de venta. Escribe el importe de cada variante o aplica un precio común a las marcadas. Al agregar la familia, las individuales marcadas pasan a formar parte de ella. Las demás siguen separadas.
- **Recordar** guarda el nombre, presentación, claves y etiquetas en la computadora. No guarda los precios ni la tanda. Usa **Solo guardar familia** para preparar una familia grande y elegir parte de ella en cada tanda. Desmarca Recordar si es un subconjunto temporal. El botón Quitar la saca de la tanda.
- En Fotografías, si se dispone de todas las fotos individuales, revisa la composición. Usa **Combinar fotos** para completar o cambiar las imágenes locales, **Ver otras** para buscar la foto comercial conjunta o **Subir foto**. Confirma que aparecen las variantes correctas. La imagen del grupo no reemplaza la de ninguna clave. Las fotos familiares personalizadas se usan en la sesión actual.
- Una lámina admite hasta seis variantes. La familia puede tener más y se reparte en láminas numeradas. Cada una ocupa un espacio de los diez disponibles. Con dos subgrupos de hasta tres claves cada uno se usan columnas. Los demás casos se indican en las filas. Si los importes de la lámina coinciden, el precio se destaca una sola vez.
- En Revisar abre una lámina y pulsa Editar para ajustar los datos de la familia. Si cambias las claves, vuelve a Fotografías. Verifica la tanda antes de exportar.

El servicio local usa familias.db en el directorio de datos de Veriux. El modo de archivo sin servicio usa almacenamiento del navegador independiente cuando está disponible. Para trabajar a diario inicia el servicio. No hacen falta nuevas dependencias para familias.

## Pruebas
QA_FAMILIAS.py usa Chromium y un directorio temporal con fotografías sintéticas, sin cargos de Brave. Ejecuta también QA_UI01.py, QA_BRAVE.py, QA_RESPALDO.py y QA_ENTREGA.py.
