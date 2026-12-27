Preparar diez estados diarios de productos para papelerías. Medir minutos de preparación y errores antes de ampliar.

- U01 Plantilla vertical 1080 × 1920 con logo, nombre y precio. Hecho y probado en Linux.
- U02 Crear cola editable de diez claves distintas con revisión individual. Impedir duplicados y datos incompletos. Hecho y probado en Linux (16 pruebas de QA); Windows pendiente.
- U02B Buscador de fotografías: búsqueda por clave, por lote, alternativas cuando no hay resultados y carga desde el portapapeles. Hecho y probado en Linux (44 comprobaciones de QA); Windows pendiente.
- U02C Biblioteca permanente de fotografías: guardar, aprobar, principal, reutilizar sin internet, duplicados por SHA-256 y cobertura sobre el catálogo cargado. Hecho y probado en Linux (15 puntos de QA + regresión completa); Windows pendiente de prueba en ese sistema.
- U02C.1 Extensión de Chrome para captura asistida (menú «Enviar a Veriux», sesión de lote, token de vinculación, fotos pendientes de aprobación). Hecho y probado en Linux; Windows pendiente.
- U02C.1-R01A.2 Consolidación: trabajo cerrado en un commit local con etiqueta `v0.3.0-rc.1`, pruebas reutilizables de la extensión en el repositorio (`QA_EXT_U02C1.py`, 18 comprobaciones sin navegador) y documentación al día (ADR-009, guía, README, hoja de ruta). Pendientes declarados: transferencia automática del lote desde Veriux, captura HTTPS completa mediante la extensión, menú contextual nativo, Google Imágenes con interacción humana, Chrome estable y Windows.
- U03 Medir en campo el tiempo real de preparación con el catálogo de Vero. Pendiente de autorización.
