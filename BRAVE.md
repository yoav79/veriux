# Fotografías con Brave

Desde la carpeta instalada de Veriux, detén el servicio anterior. En Ubuntu ejecuta
`.venv/bin/python configurar_brave.py` y pega la clave de Brave Image Search en
el aviso oculto. Después ejecuta `bash iniciar.sh`. En Windows usa
`.venv\Scripts\python.exe configurar_brave.py` e `iniciar.bat`.
Abre la dirección local que muestra el servicio. El doble clic en ABRIR.html
conserva el flujo manual sin conexión.

La clave se guarda como texto local en brave.key, en la carpeta de datos de
Veriux (normalmente ~/.local/share/veriux en Linux o %LOCALAPPDATA%\Veriux
en Windows). En Linux el archivo tiene permisos 600. Para cambiarla repite
la configuración. Para quitarla borra ese archivo. BRAVE_API_KEY en el
entorno del servicio tiene prioridad. No compartas la carpeta de datos.

Al continuar desde Productos se consulta Brave por cada foto faltante.
Se envía la descripción o tu consulta editada. Evita escribir datos privados.
Ver otras muestra hasta doce resultados de la misma búsqueda. Buscar con
otro texto consume otra consulta. Si el original falla se intenta mostrar
la miniatura. Comprueba nitidez, variante y permiso de uso antes de aprobar.
Subir foto también funciona sin clave. Correcta o Aprobar todas y continuar
guarda la foto en la biblioteca local como principal para la clave individual.
Una foto representativa de grupo no se asigna a todas las variantes.
La confirmación comercial en el paso tres sigue siendo independiente.

## Validación

Ejecuta QA_BRAVE.py y QA_UI01.py con Playwright y Chromium instalados.
El primero simula Brave y las descargas externas. Ambos aíslan los datos.
Para la prueba real compara dos productos sin foto, cambia una sugerencia,
aprueba las dos y vuelve a seleccionar las mismas claves tras recargar.
Guarda tus publicaciones antes de recargar porque la bandeja es temporal.
