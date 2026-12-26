# Decisiones del piloto
## ADR-001 · Ejecución local
HTML y Canvas sin servidor para probar en Windows y Linux con doble clic. Evita instalar Python en el equipo de ventas. El navegador no conserva borradores en esta etapa.
## ADR-002 · Importación
Leer el formato binario XLS mediante xlrd en desarrollo. Cruzar PUBLICAR con Sheet por Clave como texto, conservando espacios internos y ceros. Filtrar Total positivo en Sheet. Rechazar duplicados. Ignorar costos y precios hasta conocer la unidad y fuente comercial. El reporte es una fotografía histórica.
## ADR-003 · Fotos
Vero confirma la correspondencia y permiso de cada archivo local. Mantener proporción y logo original. En la siguiente versión asociar cada foto a su clave y pedir revisión si cambia la descripción.
## ADR-004 · Composición
Una plantilla vertical de 1080 × 1920, nombre ajustable, precio de dos decimales y unidad obligatoria. Bloquear exportación con texto desbordado. Revisar en teléfono las zonas cubiertas por WhatsApp.
## ADR-005 · Salida
PNG por clave, entrega manual. Para lotes, separar fecha prevista, exportación y publicación confirmada. Solo esta última contará en el historial de repetición.
## ADR-006 · Bandeja de publicaciones
Hasta 10 publicaciones simultáneas en una sola página, cada una con su clave, nombre original, nombre comercial, precio, unidad, fotografía, confirmación y posición. Estados: LISTA (completa y confirmada), INCOMPLETA (le faltan datos) y BORRADOR (apartada para terminar después). Claves duplicadas y Undécima publicación se bloquean con aviso. El estado y los datos viven separados del dibujo: una sola función genera el estado 1080 × 1920 para la vista previa, las miniaturas y la descarga. Cambiar precio, nombre, unidad o foto reinicia la confirmación. Todo vive en memoria durante la sesión (sin base de datos ni persistencia permanente) y `beforeunload` avisa antes de salir. Las fotografías se reducen a 1600 px y se liberan al borrar o descartar para no agotar la memoria.
